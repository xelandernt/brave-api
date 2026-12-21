import niquests
import pytest
from pydantic import ValidationError

from brave_api.client import AsyncBrave, Brave
from brave_api.llm_context.models import LLMContextQueryParams
from brave_api.local_search.models import LocalSearchQueryParams
from brave_api.location import Location
from brave_api.news_search.models import NewsSearchQueryParams
from brave_api.video_search.models import VideoSearchQueryParams
from brave_api.web_search.models import WebSearchQueryParams
from tests.client.fakes import (
    AsyncGetStub,
    AsyncPostStub,
    FakeResponse,
    SyncGetStub,
    SyncPostStub,
)

LOCATION = Location(
    lat=37.7749,
    long=-122.4194,
    timezone="America/Los_Angeles",
    city="San Francisco",
    state="CA",
    state_name="California",
    country="US",
    postal_code="94103",
)


def test_location_only_emits_the_fields_that_are_set() -> None:
    assert Location(lat=1.5, long=2.5, city="Paris").to_headers() == {
        "X-Loc-Lat": "1.5",
        "X-Loc-Long": "2.5",
        "X-Loc-City": "Paris",
    }
    assert LOCATION.to_headers({"lat", "long"}) == {
        "X-Loc-Lat": "37.7749",
        "X-Loc-Long": "-122.4194",
    }


def test_location_rejects_misspelled_fields_and_cannot_be_mutated() -> None:
    # The local search models call these latitude/longitude; a mix-up must not
    # silently send a search without location.
    with pytest.raises(ValidationError):
        Location.model_validate({"latitude": 1.0, "longitude": 2.0})

    location = Location(city="Paris")
    with pytest.raises(ValidationError):
        location.city = "Paris\r\nX-Injected: 1"  # type: ignore[misc]


def test_location_normalizes_whitespace_and_pairs_coordinates() -> None:
    assert Location(city="  Paris ").to_headers() == {"X-Loc-City": "Paris"}
    assert Location(city="München").to_headers() == {"X-Loc-City": "München"}

    with pytest.raises(ValidationError):
        Location(lat=1.0)
    with pytest.raises(ValidationError):
        Location(long=1.0)
    with pytest.raises(ValidationError):
        Location(city="   ")


def test_location_rejects_values_that_cannot_be_sent_as_headers() -> None:
    with pytest.raises(ValidationError):
        Location.model_validate({"lat": 91, "long": 0})  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        Location(country="USA")
    with pytest.raises(ValidationError):
        Location(city="東京")
    with pytest.raises(ValidationError):
        Location(city="Paris\r\nX-Injected: 1")


def test_sync_per_call_api_version_overrides_the_client_default(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    get = SyncGetStub(
        [
            FakeResponse({"type": "search"}),
            FakeResponse({"type": "news", "query": {"original": "python"}}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = Brave(api_key="token", client=session, api_version="2023-10-11")

    client.web_search(WebSearchQueryParams(q="python"))
    client.news_search(NewsSearchQueryParams(q="python"), api_version="2023-08-17")

    web_headers = get.calls[0]["headers"]
    news_headers = get.calls[1]["headers"]
    assert web_headers is not None
    assert news_headers is not None
    assert web_headers["Api-Version"] == "2023-10-11"
    assert news_headers["Api-Version"] == "2023-08-17"


def test_sync_location_headers_are_limited_to_what_each_endpoint_accepts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    get = SyncGetStub(
        [
            FakeResponse({"type": "search"}),
            FakeResponse({}),
            FakeResponse({"type": "local_pois", "results": []}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = Brave(api_key="token", client=session)

    client.web_search(WebSearchQueryParams(q="coffee"), location=LOCATION)
    client.llm_context(LLMContextQueryParams(q="coffee"), location=LOCATION)
    client.local_pois(LocalSearchQueryParams(ids=["loc-1"]), location=LOCATION)

    web, llm, pois = (call["headers"] or {} for call in get.calls)
    assert web["X-Loc-Timezone"] == "America/Los_Angeles"
    assert web["X-Loc-State-Name"] == "California"
    assert web["X-Loc-Postal-Code"] == "94103"
    assert "X-Loc-Timezone" not in llm
    assert llm["X-Loc-City"] == "San Francisco"
    assert {name for name in pois if name.startswith("X-Loc-")} == {
        "X-Loc-Lat",
        "X-Loc-Long",
    }
    assert "Api-Version" not in web


def test_sync_search_can_be_sent_as_post_with_a_json_body(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    post = SyncPostStub(
        [
            FakeResponse({"type": "search"}),
            FakeResponse({"type": "videos", "query": {"original": "python"}}),
        ]
    )
    monkeypatch.setattr(session, "post", post)
    client = Brave(api_key="token", client=session)

    response = client.web_search(
        WebSearchQueryParams(
            q="python",
            count=5,
            extra_snippets=True,
            result_filter="web, news",
            goggles=["https://example.com/a.goggle"],
        ),
        method="POST",
        location=Location(city="Berlin"),
    )
    client.video_search(VideoSearchQueryParams(q="python"), method="POST")

    assert response.parsed_data.type == "search"
    call = post.calls[0]
    assert call["url"].endswith("/web/search")
    assert call["params"] is None
    assert call["json"] == {
        "q": "python",
        "count": 5,
        "extra_snippets": True,
        "result_filter": ["web", "news"],
        "goggles": ["https://example.com/a.goggle"],
    }
    assert call["headers"] is not None
    assert call["headers"]["Content-Type"] == "application/json"
    assert call["headers"]["X-Loc-City"] == "Berlin"
    assert post.calls[1]["url"].endswith("/videos/search")
    assert post.calls[1]["json"] == {"q": "python"}


def test_sync_search_rejects_unknown_methods() -> None:
    client = Brave(api_key="token")

    with pytest.raises(ValueError):
        client.web_search(
            WebSearchQueryParams(q="python"),
            method="PUT",  # type: ignore[arg-type]
        )


async def test_async_search_supports_post_location_and_api_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.AsyncSession()
    get = AsyncGetStub([FakeResponse({"type": "search"})])
    post = AsyncPostStub([FakeResponse({})])
    monkeypatch.setattr(session, "get", get)
    monkeypatch.setattr(session, "post", post)
    client = AsyncBrave(api_key="token", client=session)

    await client.web_search(
        WebSearchQueryParams(q="coffee"),
        location=LOCATION,
        api_version="2023-10-11",
    )
    await client.llm_context(
        LLMContextQueryParams(q="coffee", enable_source_metadata=True),
        method="POST",
        api_version="2026-07-31",
    )

    get_headers = get.calls[0]["headers"]
    post_headers = post.calls[0]["headers"]
    assert get_headers is not None
    assert post_headers is not None
    assert get_headers["X-Loc-Lat"] == "37.7749"
    assert get_headers["Api-Version"] == "2023-10-11"
    assert post.calls[0]["url"].endswith("/llm/context")
    assert post.calls[0]["json"] == {"q": "coffee", "enable_source_metadata": True}
    assert post_headers["Api-Version"] == "2026-07-31"
