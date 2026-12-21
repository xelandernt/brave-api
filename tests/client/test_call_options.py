"""Every public client method must honour the per-call options it accepts."""

import inspect
from dataclasses import dataclass, field

import niquests
import pytest
from pydantic import BaseModel

from brave_api.answers.models import AnswersRequest
from brave_api.client import AsyncBrave, Brave
from brave_api.image_search.models import ImageSearchAPIParams
from brave_api.llm_context.models import LLMContextQueryParams
from brave_api.local_search.models import (
    LocalDescriptionsQueryParams,
    LocalSearchQueryParams,
    PlaceSearchQueryParams,
)
from brave_api.location import LOCATION_HEADER_NAMES, Location
from brave_api.news_search.models import NewsSearchQueryParams
from brave_api.rich_search.models import RichSearchQueryParams
from brave_api.spellcheck.models import SpellcheckQueryParams
from brave_api.suggest.models import SuggestSearchQueryParams
from brave_api.summarizer_search.models import (
    SummarizerEntityInfoQueryParams,
    SummarizerQueryParams,
)
from brave_api.video_search.models import VideoSearchQueryParams
from brave_api.web_search.models import WebSearchQueryParams
from tests.client.fakes import (
    AsyncGetStub,
    AsyncPostStub,
    FakeAsyncResponse,
    FakeResponse,
    RequestCall,
    SyncGetStub,
    SyncPostStub,
)

pytestmark = pytest.mark.filterwarnings("ignore::DeprecationWarning")

ALL_LOCATION_FIELDS = frozenset(LOCATION_HEADER_NAMES)
FULL_LOCATION = Location(
    lat=37.7749,
    long=-122.4194,
    timezone="America/Los_Angeles",
    city="San Francisco",
    state="CA",
    state_name="California",
    country="US",
    postal_code="94103",
)


@dataclass(frozen=True)
class Case:
    name: str
    query: BaseModel
    path: str
    verb: str = "GET"
    streams: bool = False
    supports_post: bool = False
    location_fields: frozenset[str] = field(default_factory=frozenset)


SUMMARIZER = SummarizerQueryParams(key="k")
ANSWERS = AnswersRequest(messages=[{"role": "user", "content": "hi"}])
CASES = [
    Case(
        "web_search",
        WebSearchQueryParams(q="x"),
        "/web/search",
        supports_post=True,
        location_fields=ALL_LOCATION_FIELDS,
    ),
    Case("rich_search", RichSearchQueryParams(callback_key="cb"), "/web/rich"),
    Case("image_search", ImageSearchAPIParams(q="x"), "/images/search"),
    Case(
        "news_search",
        NewsSearchQueryParams(q="x"),
        "/news/search",
        supports_post=True,
    ),
    Case(
        "video_search",
        VideoSearchQueryParams(q="x"),
        "/videos/search",
        supports_post=True,
    ),
    Case("spellcheck", SpellcheckQueryParams(q="x"), "/spellcheck/search"),
    Case("suggest", SuggestSearchQueryParams(q="x"), "/suggest/search"),
    Case(
        "local_pois",
        LocalSearchQueryParams(ids=["loc-1"]),
        "/local/pois",
        location_fields=frozenset({"lat", "long"}),
    ),
    Case(
        "place_search",
        PlaceSearchQueryParams(location="berlin"),
        "/local/place_search",
    ),
    Case(
        "local_descriptions",
        LocalDescriptionsQueryParams(ids=["loc-1"]),
        "/local/descriptions",
    ),
    Case(
        "llm_context",
        LLMContextQueryParams(q="x"),
        "/llm/context",
        supports_post=True,
        location_fields=ALL_LOCATION_FIELDS - {"timezone"},
    ),
    Case("answers", ANSWERS, "/chat/completions", verb="POST"),
    Case(
        "answers_streaming",
        ANSWERS,
        "/chat/completions",
        verb="POST",
        streams=True,
    ),
    Case("summarizer_search", SUMMARIZER, "/summarizer/search"),
    Case("summarizer_summary", SUMMARIZER, "/summarizer/summary"),
    Case("summarizer_title", SUMMARIZER, "/summarizer/title"),
    Case("summarizer_enrichments", SUMMARIZER, "/summarizer/enrichments"),
    Case("summarizer_followups", SUMMARIZER, "/summarizer/followups"),
    Case(
        "summarizer_entity_info",
        SummarizerEntityInfoQueryParams(key="k"),
        "/summarizer/entity_info",
    ),
    Case(
        "summarizer_summary_streaming",
        SUMMARIZER,
        "/summarizer/summary_streaming",
        streams=True,
    ),
]
CASE_IDS = [case.name for case in CASES]
POST_CASES = [case for case in CASES if case.supports_post]
POST_CASE_IDS = [case.name for case in POST_CASES]


def _public_methods(client_type: type) -> set[str]:
    return {
        name
        for name, member in inspect.getmembers(client_type, inspect.isfunction)
        if not name.startswith("_")
    }


def _sync_call(case: Case, **options: object) -> tuple[RequestCall, int, int]:
    session = niquests.Session()
    get = SyncGetStub([FakeResponse({})])
    post = SyncPostStub([FakeResponse({})])
    session.get = get  # type: ignore[method-assign]
    session.post = post  # type: ignore[method-assign]
    client = Brave(api_key="token", client=session, api_version="client-default")

    getattr(client, case.name)(case.query, **options)

    calls = get.calls + post.calls
    assert len(calls) == 1
    return calls[0], len(get.calls), len(post.calls)


async def _async_call(case: Case, **options: object) -> tuple[RequestCall, int, int]:
    session = niquests.AsyncSession()
    response = FakeAsyncResponse({}) if case.streams else FakeResponse({})
    get = AsyncGetStub([response])
    post = AsyncPostStub([response])
    session.get = get  # type: ignore[method-assign]
    session.post = post  # type: ignore[method-assign]
    client = AsyncBrave(api_key="token", client=session, api_version="client-default")

    await getattr(client, case.name)(case.query, **options)

    calls = get.calls + post.calls
    assert len(calls) == 1
    return calls[0], len(get.calls), len(post.calls)


def _location_header_names(headers: dict[str, str] | None) -> set[str]:
    return {name for name in headers or {} if name.startswith("X-Loc-")}


def test_every_public_method_is_covered_by_a_case() -> None:
    assert _public_methods(Brave) == set(CASE_IDS)
    assert _public_methods(AsyncBrave) == set(CASE_IDS)


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_sync_method_sends_its_request_and_per_call_api_version(case: Case) -> None:
    default_call, _, _ = _sync_call(case)
    call, gets, posts = _sync_call(case, api_version="2099-01-01")

    assert call["url"].endswith(case.path)
    assert (gets, posts) == ((1, 0) if case.verb == "GET" else (0, 1))
    assert bool(call["stream"]) is case.streams
    assert default_call["headers"] is not None
    assert default_call["headers"]["Api-Version"] == "client-default"
    assert call["headers"] is not None
    assert call["headers"]["Api-Version"] == "2099-01-01"
    assert _location_header_names(call["headers"]) == set()


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
async def test_async_method_sends_its_request_and_per_call_api_version(
    case: Case,
) -> None:
    default_call, _, _ = await _async_call(case)
    call, gets, posts = await _async_call(case, api_version="2099-01-01")

    assert call["url"].endswith(case.path)
    assert (gets, posts) == ((1, 0) if case.verb == "GET" else (0, 1))
    assert bool(call["stream"]) is case.streams
    assert default_call["headers"] is not None
    assert default_call["headers"]["Api-Version"] == "client-default"
    assert call["headers"] is not None
    assert call["headers"]["Api-Version"] == "2099-01-01"
    assert _location_header_names(call["headers"]) == set()


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
async def test_location_is_sent_only_where_the_endpoint_accepts_it(
    case: Case,
) -> None:
    for client_type in (Brave, AsyncBrave):
        parameters = inspect.signature(getattr(client_type, case.name)).parameters
        assert ("location" in parameters) is bool(case.location_fields)
    if not case.location_fields:
        return

    expected = {LOCATION_HEADER_NAMES[name] for name in case.location_fields}
    sync_call, _, _ = _sync_call(case, location=FULL_LOCATION)
    async_call, _, _ = await _async_call(case, location=FULL_LOCATION)

    assert _location_header_names(sync_call["headers"]) == expected
    assert _location_header_names(async_call["headers"]) == expected
    assert sync_call["headers"] is not None
    assert sync_call["headers"]["X-Loc-Lat"] == "37.7749"


@pytest.mark.parametrize("case", CASES, ids=CASE_IDS)
def test_method_keyword_exists_only_on_endpoints_that_accept_post(case: Case) -> None:
    for client_type in (Brave, AsyncBrave):
        parameters = inspect.signature(getattr(client_type, case.name)).parameters
        assert ("method" in parameters) is case.supports_post


@pytest.mark.parametrize("case", POST_CASES, ids=POST_CASE_IDS)
async def test_post_capable_methods_send_a_json_body(case: Case) -> None:
    options: dict[str, object] = {"method": "POST", "api_version": "2099-01-01"}
    if case.location_fields:
        options["location"] = FULL_LOCATION

    for call, gets, posts in (
        _sync_call(case, **options),
        await _async_call(case, **options),
    ):
        assert (gets, posts) == (0, 1)
        assert call["url"].endswith(case.path)
        assert call["params"] is None
        assert call["json"] == {"q": "x"}
        assert call["headers"] is not None
        assert call["headers"]["Content-Type"] == "application/json"
        assert call["headers"]["Api-Version"] == "2099-01-01"
        assert _location_header_names(call["headers"]) == {
            LOCATION_HEADER_NAMES[name] for name in case.location_fields
        }

    get_call, gets, posts = _sync_call(case, method="GET")
    assert (gets, posts) == (1, 0)
    assert get_call["params"] == {"q": "x"}


@pytest.mark.parametrize("case", POST_CASES, ids=POST_CASE_IDS)
async def test_post_capable_methods_reject_unknown_http_methods(case: Case) -> None:
    sync_session = niquests.Session()
    async_session = niquests.AsyncSession()
    sync_get, sync_post = SyncGetStub([]), SyncPostStub([])
    async_get, async_post = AsyncGetStub([]), AsyncPostStub([])
    sync_session.get = sync_get  # type: ignore[method-assign]
    sync_session.post = sync_post  # type: ignore[method-assign]
    async_session.get = async_get  # type: ignore[method-assign]
    async_session.post = async_post  # type: ignore[method-assign]

    with pytest.raises(ValueError, match="Unsupported method"):
        getattr(Brave(api_key="token", client=sync_session), case.name)(
            case.query, method="PUT"
        )
    with pytest.raises(ValueError, match="Unsupported method"):
        await getattr(AsyncBrave(api_key="token", client=async_session), case.name)(
            case.query, method="PUT"
        )

    assert not (sync_get.calls or sync_post.calls)
    assert not (async_get.calls or async_post.calls)


def test_empty_api_version_is_rejected_instead_of_sent() -> None:
    with pytest.raises(ValueError, match="api_version cannot be empty"):
        Brave(api_key="token").web_search(WebSearchQueryParams(q="x"), api_version="")
    with pytest.raises(ValueError, match="api_version cannot be empty"):
        Brave(api_key="token", api_version=" ").web_search(WebSearchQueryParams(q="x"))
