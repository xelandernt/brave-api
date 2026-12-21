from __future__ import annotations

import abc
import asyncio
import json
import os
import time
from collections.abc import Callable
from typing import ClassVar, Final, Literal, TypeVar

import niquests
import typing_extensions
from pydantic import BaseModel

from brave_api.answers.models import (
    AnswersApiResponse,
    AnswersRequest,
    AnswersStreamingEvent,
)
from brave_api.constants import BRAVE_API_KEY_ENV_VAR
from brave_api.image_search.models import ImageSearchAPIParams, ImageSearchApiResponse
from brave_api.llm_context.models import LLMContextApiResponse, LLMContextQueryParams
from brave_api.local_search.models import (
    LocalDescriptionsQueryParams,
    LocalDescriptionsSearchApiResponse,
    LocalPoiSearchApiResponse,
    LocalSearchQueryParams,
    PlaceSearchApiResponse,
    PlaceSearchQueryParams,
)
from brave_api.location import Location
from brave_api.news_search.models import NewsSearchApiResponse, NewsSearchQueryParams
from brave_api.response import AsyncResponse, Response
from brave_api.retries import RetryConfig
from brave_api.rich_search.models import RichSearchApiResponse, RichSearchQueryParams
from brave_api.spellcheck.models import SpellcheckApiResponse, SpellcheckQueryParams
from brave_api.suggest.models import SuggestSearchApiResponse, SuggestSearchQueryParams
from brave_api.summarizer_search.models import (
    SummarizerEnrichmentsApiResponse,
    SummarizerEntityInfoApiResponse,
    SummarizerEntityInfoQueryParams,
    SummarizerFollowupsApiResponse,
    SummarizerQueryParams,
    SummarizerSearchApiResponse,
    SummarizerStreamingEvent,
    SummarizerSummaryApiResponse,
    SummarizerTitleApiResponse,
)
from brave_api.video_search.models import VideoSearchApiResponse, VideoSearchQueryParams
from brave_api.web_search.models import WebSearchApiResponse, WebSearchQueryParams

ResponseModelT = TypeVar("ResponseModelT", bound=BaseModel)
DEFAULT_RETRY_CONFIG: Final[RetryConfig] = RetryConfig()

HeadersMap = dict[str, str]
JsonObject = dict[str, object]
ProxyConfig = dict[str, str]
QueryParamValue = str | list[str] | None
QueryParams = dict[str, QueryParamValue]
HttpMethod = Literal["GET", "POST"]

# Which `Location` fields each endpoint accepts as `X-Loc-*` headers.
_WEB_LOCATION_FIELDS: Final[frozenset[str]] = frozenset(
    {"lat", "long", "timezone", "city", "state", "state_name", "country", "postal_code"}
)
_LLM_CONTEXT_LOCATION_FIELDS: Final[frozenset[str]] = _WEB_LOCATION_FIELDS - {
    "timezone"
}
_LOCAL_POIS_LOCATION_FIELDS: Final[frozenset[str]] = frozenset({"lat", "long"})


def _location_headers(
    location: Location | None, fields: frozenset[str]
) -> HeadersMap | None:
    if location is None:
        return None
    return location.to_headers(fields)


def _coerce_json_object(value: object) -> JsonObject | None:
    if not isinstance(value, dict):
        return None

    payload: JsonObject = {}
    for key, item in value.items():
        if not isinstance(key, str):
            raise TypeError(f"JSON object keys must be strings, got {type(key)!r}")
        payload[key] = _coerce_json_value(item)
    return payload


def _coerce_json_value(value: object) -> object:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [_coerce_json_value(item) for item in value]

    parsed_object = _coerce_json_object(value)
    if parsed_object is not None:
        return parsed_object

    raise TypeError(f"Unsupported JSON value type: {type(value)!r}")


def _normalize_query_item(value: object) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int, float)):
        return str(value)
    raise TypeError(f"Unsupported query list item type: {type(value)!r}")


def _normalize_query_value(value: object) -> QueryParamValue:
    if value is None:
        return None
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (str, int, float)):
        return str(value)
    if isinstance(value, list):
        return [_normalize_query_item(item) for item in value]
    raise TypeError(f"Unsupported query parameter type: {type(value)!r}")


def _parse_streaming_event(line: str) -> SummarizerStreamingEvent:
    event: str | None = None
    payload = line
    text: str | None = None
    parsed_json: JsonObject | None = None

    if line.startswith("event:"):
        event = line.split(":", 1)[1].strip()
        payload = ""
    elif line.startswith("data:"):
        payload = line.split(":", 1)[1].strip()

    if payload:
        try:
            loaded_payload: object = json.loads(payload)
        except json.JSONDecodeError:
            text = payload
        else:
            parsed_json = _coerce_json_object(loaded_payload)
            if parsed_json is not None:
                maybe_text = (
                    parsed_json.get("text")
                    or parsed_json.get("content")
                    or parsed_json.get("data")
                )
                if isinstance(maybe_text, str):
                    text = maybe_text
            else:
                text = payload

    return SummarizerStreamingEvent(
        raw=line,
        event=event,
        text=text,
        payload_json=parsed_json,
    )


def _extract_answers_text(response: AnswersApiResponse) -> str | None:
    if not response.choices:
        return None

    first_choice = response.choices[0]
    if first_choice.delta is not None and isinstance(first_choice.delta.content, str):
        return first_choice.delta.content
    if first_choice.message is not None and isinstance(
        first_choice.message.content, str
    ):
        return first_choice.message.content
    return None


def _parse_answers_streaming_event(line: str) -> AnswersStreamingEvent:
    event: str | None = None
    payload = line
    text: str | None = None
    done = False
    chunk: AnswersApiResponse | None = None

    if line.startswith("event:"):
        event = line.split(":", 1)[1].strip()
        payload = ""
    elif line.startswith("data:"):
        payload = line.split(":", 1)[1].strip()

    if payload:
        if payload == "[DONE]":
            done = True
        else:
            try:
                loaded_payload: object = json.loads(payload)
            except json.JSONDecodeError:
                text = payload
            else:
                parsed_object = _coerce_json_object(loaded_payload)
                if parsed_object is not None:
                    chunk = AnswersApiResponse.model_validate(parsed_object)
                    text = _extract_answers_text(chunk)
                else:
                    text = payload

    return AnswersStreamingEvent(
        raw=line,
        event=event,
        text=text,
        done=done,
        chunk=chunk,
    )


def _buffer_streaming_error_response(
    response: niquests.Response, *, stream: bool
) -> None:
    status_code = response.status_code
    if stream and status_code is not None and status_code >= 400:
        _ = response.content


async def _buffer_async_streaming_error_response(
    response: niquests.AsyncResponse,
) -> None:
    status_code = response.status_code
    if status_code is not None and status_code >= 400:
        _ = await response.content


class _BraveBase(abc.ABC):
    _default_base_url: ClassVar[str] = "https://api.search.brave.com/res/v1"
    _api_key_env_var: ClassVar[str] = BRAVE_API_KEY_ENV_VAR

    def __init__(
        self,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        api_version: str | None = None,
        proxy: str | None = None,
        retry_config: RetryConfig | None = DEFAULT_RETRY_CONFIG,
    ) -> None:
        self.base_url = base_url or self._default_base_url
        self._provided_api_key = api_key
        self._api_version = api_version
        self._proxy = proxy
        self._retry_config = retry_config

    def _build_url(self, path: str) -> str:
        return f"{self.base_url}{path}"

    def _get_api_key(self) -> str:
        api_key = self._provided_api_key or os.getenv(self._api_key_env_var)
        if not api_key:
            raise ValueError(
                f"API key is required. Set it via environment variable {self._api_key_env_var} or pass it to the client."
            )
        return api_key

    def _build_auth_headers(self) -> HeadersMap:
        return {"X-Subscription-Token": self._get_api_key()}

    def _build_headers(
        self,
        *,
        content_type: str | None = None,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> HeadersMap:
        headers: HeadersMap = {"Accept": "application/json"}
        headers.update(self._build_auth_headers())
        if content_type is not None:
            headers["Content-Type"] = content_type
        # A per-call version wins over the client-wide default.
        version = api_version if api_version is not None else self._api_version
        if version is not None:
            if not version.strip():
                raise ValueError(
                    "api_version cannot be empty; omit it to use the endpoint's latest version"
                )
            headers["Api-Version"] = version
        if extra_headers:
            headers.update(extra_headers)
        return headers

    def _build_request(
        self,
        path: str,
        query_params: BaseModel,
        *,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> tuple[str, HeadersMap, QueryParams]:
        headers = self._build_headers(
            api_version=api_version, extra_headers=extra_headers
        )
        params: QueryParams = {}
        for key, value in query_params.model_dump(
            exclude_none=True,
            exclude_unset=True,
        ).items():
            params[key] = _normalize_query_value(value)
        return self._build_url(path), headers, params

    def _build_json_request(
        self,
        path: str,
        payload_model: BaseModel,
        *,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> tuple[str, HeadersMap, JsonObject]:
        headers = self._build_headers(
            content_type="application/json",
            api_version=api_version,
            extra_headers=extra_headers,
        )
        payload = _coerce_json_object(
            payload_model.model_dump(
                exclude_none=True,
                exclude_unset=True,
            )
        )
        if payload is None:
            raise TypeError("Request body must serialize to a JSON object")
        # Search request models keep `result_filter` as the comma delimited
        # string used in query strings; a JSON body takes a list.
        result_filter = payload.get("result_filter")
        if isinstance(result_filter, str):
            payload["result_filter"] = result_filter.split(",")
        return self._build_url(path), headers, payload

    def _build_proxies(self) -> ProxyConfig | None:
        if self._proxy is None:
            return None
        return {
            "http": self._proxy,
            "https": self._proxy,
        }

    def _should_retry_status(
        self, status_code: int | None, attempt: int, attempts: int
    ) -> bool:
        return (
            self._retry_config is not None
            and attempt < attempts
            and status_code is not None
            and self._retry_config.should_retry_status(status_code)
        )

    def _get_status_retry_delay(
        self,
        response: niquests.Response | niquests.AsyncResponse,
        attempt: int,
        attempts: int,
    ) -> float | None:
        """Return how long to wait before retrying, or None to not retry."""
        retry_config = self._retry_config
        if retry_config is None or not self._should_retry_status(
            response.status_code, attempt, attempts
        ):
            return None

        return retry_config.strategy.get_delay(attempt, response=response)

    def _get_error_retry_delay(
        self, error: Exception, attempt: int, attempts: int
    ) -> float | None:
        """Return how long to wait before retrying, or None to re-raise."""
        if self._retry_config is None or attempt == attempts:
            return None
        return self._retry_config.strategy.get_delay(attempt, error=error)


class _AsyncBraveTransport(_BraveBase):
    """Request, retry and response handling shared by the async clients."""

    def __init__(
        self,
        client: niquests.AsyncSession | None = None,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        api_version: str | None = None,
        proxy: str | None = None,
        retry_config: RetryConfig | None = DEFAULT_RETRY_CONFIG,
    ) -> None:
        super().__init__(
            base_url=base_url,
            api_key=api_key,
            api_version=api_version,
            proxy=proxy,
            retry_config=retry_config,
        )
        self._client = client if client is not None else niquests.AsyncSession()

    async def _request(
        self,
        path: str,
        query: BaseModel,
        response_model: type[ResponseModelT],
        *,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> Response[ResponseModelT]:
        url, headers, query_params = self._build_request(
            path,
            query,
            api_version=api_version,
            extra_headers=extra_headers,
        )
        proxies = self._build_proxies()
        attempts = self._retry_config.max_attempts if self._retry_config else 1
        retryable_exceptions = (
            self._retry_config.retryable_exceptions if self._retry_config else ()
        )

        for attempt in range(1, attempts + 1):
            try:
                response: niquests.Response = await self._client.get(
                    url,
                    headers=headers,
                    params=query_params,
                    proxies=proxies,
                    stream=False,
                )
            except retryable_exceptions as error:
                retry_delay = self._get_error_retry_delay(error, attempt, attempts)
                if retry_delay is None:
                    raise
                await asyncio.sleep(retry_delay)
                continue

            retry_delay = self._get_status_retry_delay(response, attempt, attempts)
            if retry_delay is not None:
                await asyncio.sleep(retry_delay)
                continue

            response.raise_for_status()
            return Response(response, response_model)

        raise AssertionError("unreachable")

    async def _request_streaming(
        self,
        path: str,
        query: BaseModel,
        response_model: type[ResponseModelT],
        *,
        line_parser: Callable[[str], ResponseModelT] | None = None,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> AsyncResponse[ResponseModelT]:
        url, headers, query_params = self._build_request(
            path,
            query,
            api_version=api_version,
            extra_headers=extra_headers,
        )
        proxies = self._build_proxies()
        attempts = self._retry_config.max_attempts if self._retry_config else 1
        retryable_exceptions = (
            self._retry_config.retryable_exceptions if self._retry_config else ()
        )

        for attempt in range(1, attempts + 1):
            try:
                response: niquests.AsyncResponse = await self._client.get(
                    url,
                    headers=headers,
                    params=query_params,
                    proxies=proxies,
                    stream=True,
                )
            except retryable_exceptions as error:
                retry_delay = self._get_error_retry_delay(error, attempt, attempts)
                if retry_delay is None:
                    raise
                await asyncio.sleep(retry_delay)
                continue

            await _buffer_async_streaming_error_response(response)
            retry_delay = self._get_status_retry_delay(response, attempt, attempts)
            if retry_delay is not None:
                await asyncio.sleep(retry_delay)
                continue

            response.raise_for_status()
            return AsyncResponse(
                response,
                response_model,
                line_parser=line_parser,
            )

        raise AssertionError("unreachable")

    async def _request_json(
        self,
        path: str,
        payload_model: BaseModel,
        response_model: type[ResponseModelT],
        *,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> Response[ResponseModelT]:
        url, headers, payload = self._build_json_request(
            path,
            payload_model,
            api_version=api_version,
            extra_headers=extra_headers,
        )
        proxies = self._build_proxies()
        attempts = self._retry_config.max_attempts if self._retry_config else 1
        retryable_exceptions = (
            self._retry_config.retryable_exceptions if self._retry_config else ()
        )

        for attempt in range(1, attempts + 1):
            try:
                response: niquests.Response = await self._client.post(
                    url,
                    headers=headers,
                    json=payload,
                    proxies=proxies,
                    stream=False,
                )
            except retryable_exceptions as error:
                retry_delay = self._get_error_retry_delay(error, attempt, attempts)
                if retry_delay is None:
                    raise
                await asyncio.sleep(retry_delay)
                continue

            retry_delay = self._get_status_retry_delay(response, attempt, attempts)
            if retry_delay is not None:
                await asyncio.sleep(retry_delay)
                continue

            response.raise_for_status()
            return Response(response, response_model)

        raise AssertionError("unreachable")

    async def _request_json_streaming(
        self,
        path: str,
        payload_model: BaseModel,
        response_model: type[ResponseModelT],
        *,
        line_parser: Callable[[str], ResponseModelT] | None = None,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> AsyncResponse[ResponseModelT]:
        url, headers, payload = self._build_json_request(
            path,
            payload_model,
            api_version=api_version,
            extra_headers=extra_headers,
        )
        proxies = self._build_proxies()
        attempts = self._retry_config.max_attempts if self._retry_config else 1
        retryable_exceptions = (
            self._retry_config.retryable_exceptions if self._retry_config else ()
        )

        for attempt in range(1, attempts + 1):
            try:
                response: niquests.AsyncResponse = await self._client.post(
                    url,
                    headers=headers,
                    json=payload,
                    proxies=proxies,
                    stream=True,
                )
            except retryable_exceptions as error:
                retry_delay = self._get_error_retry_delay(error, attempt, attempts)
                if retry_delay is None:
                    raise
                await asyncio.sleep(retry_delay)
                continue

            await _buffer_async_streaming_error_response(response)
            retry_delay = self._get_status_retry_delay(response, attempt, attempts)
            if retry_delay is not None:
                await asyncio.sleep(retry_delay)
                continue

            response.raise_for_status()
            return AsyncResponse(
                response,
                response_model,
                line_parser=line_parser,
            )

        raise AssertionError("unreachable")

    async def _search(
        self,
        path: str,
        query: BaseModel,
        response_model: type[ResponseModelT],
        *,
        method: HttpMethod,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> Response[ResponseModelT]:
        if method == "POST":
            return await self._request_json(
                path,
                query,
                response_model,
                api_version=api_version,
                extra_headers=extra_headers,
            )
        if method != "GET":
            raise ValueError(f"Unsupported method {method!r}; use 'GET' or 'POST'")
        return await self._request(
            path,
            query,
            response_model,
            api_version=api_version,
            extra_headers=extra_headers,
        )


class AsyncBrave(_AsyncBraveTransport):
    """Async Brave Search API client backed by `niquests.AsyncSession`."""

    async def web_search(
        self,
        query: WebSearchQueryParams,
        *,
        method: HttpMethod = "GET",
        location: Location | None = None,
        api_version: str | None = None,
    ) -> Response[WebSearchApiResponse]:
        return await self._search(
            "/web/search",
            query,
            WebSearchApiResponse,
            method=method,
            api_version=api_version,
            extra_headers=_location_headers(location, _WEB_LOCATION_FIELDS),
        )

    async def rich_search(
        self, query: RichSearchQueryParams, *, api_version: str | None = None
    ) -> Response[RichSearchApiResponse]:
        return await self._request(
            "/web/rich", query, RichSearchApiResponse, api_version=api_version
        )

    async def image_search(
        self, query: ImageSearchAPIParams, *, api_version: str | None = None
    ) -> Response[ImageSearchApiResponse]:
        return await self._request(
            "/images/search", query, ImageSearchApiResponse, api_version=api_version
        )

    async def news_search(
        self,
        query: NewsSearchQueryParams,
        *,
        method: HttpMethod = "GET",
        api_version: str | None = None,
    ) -> Response[NewsSearchApiResponse]:
        return await self._search(
            "/news/search",
            query,
            NewsSearchApiResponse,
            method=method,
            api_version=api_version,
        )

    async def video_search(
        self,
        query: VideoSearchQueryParams,
        *,
        method: HttpMethod = "GET",
        api_version: str | None = None,
    ) -> Response[VideoSearchApiResponse]:
        return await self._search(
            "/videos/search",
            query,
            VideoSearchApiResponse,
            method=method,
            api_version=api_version,
        )

    async def spellcheck(
        self, query: SpellcheckQueryParams, *, api_version: str | None = None
    ) -> Response[SpellcheckApiResponse]:
        return await self._request(
            "/spellcheck/search", query, SpellcheckApiResponse, api_version=api_version
        )

    async def suggest(
        self, query: SuggestSearchQueryParams, *, api_version: str | None = None
    ) -> Response[SuggestSearchApiResponse]:
        return await self._request(
            "/suggest/search", query, SuggestSearchApiResponse, api_version=api_version
        )

    async def local_pois(
        self,
        query: LocalSearchQueryParams,
        *,
        location: Location | None = None,
        api_version: str | None = None,
    ) -> Response[LocalPoiSearchApiResponse]:
        return await self._request(
            "/local/pois",
            query,
            LocalPoiSearchApiResponse,
            api_version=api_version,
            extra_headers=_location_headers(location, _LOCAL_POIS_LOCATION_FIELDS),
        )

    async def place_search(
        self, query: PlaceSearchQueryParams, *, api_version: str | None = None
    ) -> Response[PlaceSearchApiResponse]:
        return await self._request(
            "/local/place_search",
            query,
            PlaceSearchApiResponse,
            api_version=api_version,
        )

    async def local_descriptions(
        self, query: LocalDescriptionsQueryParams, *, api_version: str | None = None
    ) -> Response[LocalDescriptionsSearchApiResponse]:
        return await self._request(
            "/local/descriptions",
            query,
            LocalDescriptionsSearchApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    async def summarizer_search(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerSearchApiResponse]:
        return await self._request(
            "/summarizer/search",
            query,
            SummarizerSearchApiResponse,
            api_version=api_version,
        )

    async def llm_context(
        self,
        query: LLMContextQueryParams,
        *,
        method: HttpMethod = "GET",
        location: Location | None = None,
        api_version: str | None = None,
    ) -> Response[LLMContextApiResponse]:
        return await self._search(
            "/llm/context",
            query,
            LLMContextApiResponse,
            method=method,
            api_version=api_version,
            extra_headers=_location_headers(location, _LLM_CONTEXT_LOCATION_FIELDS),
        )

    async def answers(
        self, query: AnswersRequest, *, api_version: str | None = None
    ) -> Response[AnswersApiResponse]:
        return await self._request_json(
            "/chat/completions",
            query.model_copy(update={"stream": False}),
            AnswersApiResponse,
            api_version=api_version,
        )

    async def answers_streaming(
        self, query: AnswersRequest, *, api_version: str | None = None
    ) -> AsyncResponse[AnswersStreamingEvent]:
        return await self._request_json_streaming(
            "/chat/completions",
            query.model_copy(update={"stream": True}),
            AnswersStreamingEvent,
            line_parser=_parse_answers_streaming_event,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    async def summarizer_summary(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerSummaryApiResponse]:
        return await self._request(
            "/summarizer/summary",
            query,
            SummarizerSummaryApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    async def summarizer_title(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerTitleApiResponse]:
        return await self._request(
            "/summarizer/title",
            query,
            SummarizerTitleApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    async def summarizer_enrichments(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerEnrichmentsApiResponse]:
        return await self._request(
            "/summarizer/enrichments",
            query,
            SummarizerEnrichmentsApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    async def summarizer_followups(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerFollowupsApiResponse]:
        return await self._request(
            "/summarizer/followups",
            query,
            SummarizerFollowupsApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    async def summarizer_entity_info(
        self, query: SummarizerEntityInfoQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerEntityInfoApiResponse]:
        return await self._request(
            "/summarizer/entity_info",
            query,
            SummarizerEntityInfoApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    async def summarizer_summary_streaming(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> AsyncResponse[SummarizerStreamingEvent]:
        return await self._request_streaming(
            "/summarizer/summary_streaming",
            query,
            SummarizerStreamingEvent,
            line_parser=_parse_streaming_event,
            api_version=api_version,
        )


class _BraveTransport(_BraveBase):
    """Request, retry and response handling shared by the sync clients."""

    def __init__(
        self,
        client: niquests.Session | None = None,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        api_version: str | None = None,
        proxy: str | None = None,
        retry_config: RetryConfig | None = DEFAULT_RETRY_CONFIG,
    ) -> None:
        super().__init__(
            base_url=base_url,
            api_key=api_key,
            api_version=api_version,
            proxy=proxy,
            retry_config=retry_config,
        )
        self._client = client if client is not None else niquests.Session()

    def _request(
        self,
        path: str,
        query: BaseModel,
        *,
        stream: bool = False,
        response_model: type[ResponseModelT],
        line_parser: Callable[[str], ResponseModelT] | None = None,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> Response[ResponseModelT]:
        url, headers, query_params = self._build_request(
            path,
            query,
            api_version=api_version,
            extra_headers=extra_headers,
        )
        proxies = self._build_proxies()
        attempts = self._retry_config.max_attempts if self._retry_config else 1
        retryable_exceptions = (
            self._retry_config.retryable_exceptions if self._retry_config else ()
        )

        for attempt in range(1, attempts + 1):
            try:
                response: niquests.Response = self._client.get(
                    url,
                    headers=headers,
                    params=query_params,
                    proxies=proxies,
                    stream=stream,
                )
            except retryable_exceptions as error:
                retry_delay = self._get_error_retry_delay(error, attempt, attempts)
                if retry_delay is None:
                    raise
                time.sleep(retry_delay)
                continue

            _buffer_streaming_error_response(response, stream=stream)
            retry_delay = self._get_status_retry_delay(response, attempt, attempts)
            if retry_delay is not None:
                time.sleep(retry_delay)
                continue

            response.raise_for_status()
            return Response(
                response,
                response_model,
                line_parser=line_parser,
            )

        raise AssertionError("unreachable")

    def _request_json(
        self,
        path: str,
        payload_model: BaseModel,
        *,
        stream: bool = False,
        response_model: type[ResponseModelT],
        line_parser: Callable[[str], ResponseModelT] | None = None,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> Response[ResponseModelT]:
        url, headers, payload = self._build_json_request(
            path,
            payload_model,
            api_version=api_version,
            extra_headers=extra_headers,
        )
        proxies = self._build_proxies()
        attempts = self._retry_config.max_attempts if self._retry_config else 1
        retryable_exceptions = (
            self._retry_config.retryable_exceptions if self._retry_config else ()
        )

        for attempt in range(1, attempts + 1):
            try:
                response: niquests.Response = self._client.post(
                    url,
                    headers=headers,
                    json=payload,
                    proxies=proxies,
                    stream=stream,
                )
            except retryable_exceptions as error:
                retry_delay = self._get_error_retry_delay(error, attempt, attempts)
                if retry_delay is None:
                    raise
                time.sleep(retry_delay)
                continue

            _buffer_streaming_error_response(response, stream=stream)
            retry_delay = self._get_status_retry_delay(response, attempt, attempts)
            if retry_delay is not None:
                time.sleep(retry_delay)
                continue

            response.raise_for_status()
            return Response(
                response,
                response_model,
                line_parser=line_parser,
            )

        raise AssertionError("unreachable")

    def _search(
        self,
        path: str,
        query: BaseModel,
        *,
        response_model: type[ResponseModelT],
        method: HttpMethod,
        api_version: str | None = None,
        extra_headers: HeadersMap | None = None,
    ) -> Response[ResponseModelT]:
        if method == "POST":
            return self._request_json(
                path,
                query,
                response_model=response_model,
                api_version=api_version,
                extra_headers=extra_headers,
            )
        if method != "GET":
            raise ValueError(f"Unsupported method {method!r}; use 'GET' or 'POST'")
        return self._request(
            path,
            query,
            response_model=response_model,
            api_version=api_version,
            extra_headers=extra_headers,
        )


class Brave(_BraveTransport):
    """Synchronous Brave Search API client backed by `niquests.Session`."""

    def web_search(
        self,
        query: WebSearchQueryParams,
        *,
        method: HttpMethod = "GET",
        location: Location | None = None,
        api_version: str | None = None,
    ) -> Response[WebSearchApiResponse]:
        return self._search(
            "/web/search",
            query,
            response_model=WebSearchApiResponse,
            method=method,
            api_version=api_version,
            extra_headers=_location_headers(location, _WEB_LOCATION_FIELDS),
        )

    def rich_search(
        self, query: RichSearchQueryParams, *, api_version: str | None = None
    ) -> Response[RichSearchApiResponse]:
        return self._request(
            "/web/rich",
            query,
            response_model=RichSearchApiResponse,
            api_version=api_version,
        )

    def image_search(
        self, query: ImageSearchAPIParams, *, api_version: str | None = None
    ) -> Response[ImageSearchApiResponse]:
        return self._request(
            "/images/search",
            query,
            response_model=ImageSearchApiResponse,
            api_version=api_version,
        )

    def news_search(
        self,
        query: NewsSearchQueryParams,
        *,
        method: HttpMethod = "GET",
        api_version: str | None = None,
    ) -> Response[NewsSearchApiResponse]:
        return self._search(
            "/news/search",
            query,
            response_model=NewsSearchApiResponse,
            method=method,
            api_version=api_version,
        )

    def video_search(
        self,
        query: VideoSearchQueryParams,
        *,
        method: HttpMethod = "GET",
        api_version: str | None = None,
    ) -> Response[VideoSearchApiResponse]:
        return self._search(
            "/videos/search",
            query,
            response_model=VideoSearchApiResponse,
            method=method,
            api_version=api_version,
        )

    def spellcheck(
        self, query: SpellcheckQueryParams, *, api_version: str | None = None
    ) -> Response[SpellcheckApiResponse]:
        return self._request(
            "/spellcheck/search",
            query,
            response_model=SpellcheckApiResponse,
            api_version=api_version,
        )

    def suggest(
        self, query: SuggestSearchQueryParams, *, api_version: str | None = None
    ) -> Response[SuggestSearchApiResponse]:
        return self._request(
            "/suggest/search",
            query,
            response_model=SuggestSearchApiResponse,
            api_version=api_version,
        )

    def local_pois(
        self,
        query: LocalSearchQueryParams,
        *,
        location: Location | None = None,
        api_version: str | None = None,
    ) -> Response[LocalPoiSearchApiResponse]:
        return self._request(
            "/local/pois",
            query,
            response_model=LocalPoiSearchApiResponse,
            api_version=api_version,
            extra_headers=_location_headers(location, _LOCAL_POIS_LOCATION_FIELDS),
        )

    def place_search(
        self, query: PlaceSearchQueryParams, *, api_version: str | None = None
    ) -> Response[PlaceSearchApiResponse]:
        return self._request(
            "/local/place_search",
            query,
            response_model=PlaceSearchApiResponse,
            api_version=api_version,
        )

    def local_descriptions(
        self, query: LocalDescriptionsQueryParams, *, api_version: str | None = None
    ) -> Response[LocalDescriptionsSearchApiResponse]:
        return self._request(
            "/local/descriptions",
            query,
            response_model=LocalDescriptionsSearchApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    def summarizer_search(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerSearchApiResponse]:
        return self._request(
            "/summarizer/search",
            query,
            response_model=SummarizerSearchApiResponse,
            api_version=api_version,
        )

    def llm_context(
        self,
        query: LLMContextQueryParams,
        *,
        method: HttpMethod = "GET",
        location: Location | None = None,
        api_version: str | None = None,
    ) -> Response[LLMContextApiResponse]:
        return self._search(
            "/llm/context",
            query,
            response_model=LLMContextApiResponse,
            method=method,
            api_version=api_version,
            extra_headers=_location_headers(location, _LLM_CONTEXT_LOCATION_FIELDS),
        )

    def answers(
        self, query: AnswersRequest, *, api_version: str | None = None
    ) -> Response[AnswersApiResponse]:
        return self._request_json(
            "/chat/completions",
            query.model_copy(update={"stream": False}),
            response_model=AnswersApiResponse,
            api_version=api_version,
        )

    def answers_streaming(
        self, query: AnswersRequest, *, api_version: str | None = None
    ) -> Response[AnswersStreamingEvent]:
        return self._request_json(
            "/chat/completions",
            query.model_copy(update={"stream": True}),
            stream=True,
            response_model=AnswersStreamingEvent,
            line_parser=_parse_answers_streaming_event,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    def summarizer_summary(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerSummaryApiResponse]:
        return self._request(
            "/summarizer/summary",
            query,
            response_model=SummarizerSummaryApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    def summarizer_title(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerTitleApiResponse]:
        return self._request(
            "/summarizer/title",
            query,
            response_model=SummarizerTitleApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    def summarizer_enrichments(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerEnrichmentsApiResponse]:
        return self._request(
            "/summarizer/enrichments",
            query,
            response_model=SummarizerEnrichmentsApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    def summarizer_followups(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerFollowupsApiResponse]:
        return self._request(
            "/summarizer/followups",
            query,
            response_model=SummarizerFollowupsApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    def summarizer_entity_info(
        self, query: SummarizerEntityInfoQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerEntityInfoApiResponse]:
        return self._request(
            "/summarizer/entity_info",
            query,
            response_model=SummarizerEntityInfoApiResponse,
            api_version=api_version,
        )

    @typing_extensions.deprecated(
        "Summarizer Search API is deprecated in favor of new and improved Answers API."
    )
    def summarizer_summary_streaming(
        self, query: SummarizerQueryParams, *, api_version: str | None = None
    ) -> Response[SummarizerStreamingEvent]:
        return self._request(
            "/summarizer/summary_streaming",
            query,
            stream=True,
            response_model=SummarizerStreamingEvent,
            line_parser=_parse_streaming_event,
            api_version=api_version,
        )
