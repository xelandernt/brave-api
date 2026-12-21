import niquests
import pytest

from brave_api.client import AsyncBrave, Brave
from brave_api.retries import (
    BraveRateLimitRetryStrategy,
    ExponentialBackoffRetryStrategy,
    FixedDelayRetryStrategy,
    RetryAfterRetryStrategy,
    RetryConfig,
)
from brave_api.web_search.models import WebSearchQueryParams
from tests.client.fakes import (
    FakeResponse,
    AsyncGetStub,
    SyncGetStub,
)


def test_default_sync_client_retries_retryable_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    get = SyncGetStub([FakeResponse(status_code=503), FakeResponse({"type": "search"})])
    monkeypatch.setattr(session, "get", get)
    client = Brave(api_key="token", client=session)

    response = client.web_search(WebSearchQueryParams(q="python"))

    assert response.parsed_data.type == "search"
    assert len(get.calls) == 2


def test_sync_client_can_disable_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    session = niquests.Session()
    get = SyncGetStub([FakeResponse(status_code=503)])
    monkeypatch.setattr(session, "get", get)
    client = Brave(api_key="token", client=session, retry_config=None)

    with pytest.raises(niquests.exceptions.HTTPError):
        client.web_search(WebSearchQueryParams(q="python"))

    assert len(get.calls) == 1


def test_retry_sync_client_retries_retryable_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    get = SyncGetStub(
        [
            FakeResponse(status_code=503),
            FakeResponse({"type": "search"}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = Brave(
        api_key="token",
        client=session,
        retry_config=RetryConfig(
            max_attempts=2, strategy=FixedDelayRetryStrategy(delay_seconds=0.0)
        ),
    )

    response = client.web_search(WebSearchQueryParams(q="python"))

    assert response.parsed_data.type == "search"
    assert len(get.calls) == 2


def test_retry_sync_client_retries_connection_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    get = SyncGetStub(
        [
            niquests.exceptions.ConnectionError("boom"),
            FakeResponse({"type": "search"}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = Brave(
        api_key="token",
        client=session,
        retry_config=RetryConfig(
            max_attempts=2, strategy=FixedDelayRetryStrategy(delay_seconds=0.0)
        ),
    )

    response = client.web_search(WebSearchQueryParams(q="python"))

    assert response.parsed_data.type == "search"
    assert len(get.calls) == 2


def test_retry_sync_client_uses_retry_after_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    get = SyncGetStub(
        [
            FakeResponse(status_code=429, headers={"Retry-After": "3"}),
            FakeResponse({"type": "search"}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = Brave(
        api_key="token",
        client=session,
        retry_config=RetryConfig(
            max_attempts=2,
            strategy=RetryAfterRetryStrategy(
                fallback_strategy=ExponentialBackoffRetryStrategy(
                    base_delay_seconds=0.0,
                    max_delay_seconds=0.0,
                )
            ),
        ),
    )
    delays: list[float] = []
    monkeypatch.setattr("brave_api.client.time.sleep", delays.append)

    response = client.web_search(WebSearchQueryParams(q="python"))

    assert response.parsed_data.type == "search"
    assert delays == [3.0]


def test_retry_sync_client_uses_brave_rate_limit_headers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    get = SyncGetStub(
        [
            FakeResponse(
                status_code=429,
                headers={
                    "X-RateLimit-Remaining": "0, 14000",
                    "X-RateLimit-Reset": "1, 1234567",
                },
            ),
            FakeResponse({"type": "search"}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = Brave(
        api_key="token",
        client=session,
        retry_config=RetryConfig(
            max_attempts=2,
            strategy=BraveRateLimitRetryStrategy(
                fallback_strategy=ExponentialBackoffRetryStrategy(
                    base_delay_seconds=0.0,
                    max_delay_seconds=0.0,
                )
            ),
        ),
    )
    delays: list[float] = []
    monkeypatch.setattr("brave_api.client.time.sleep", delays.append)

    response = client.web_search(WebSearchQueryParams(q="python"))

    assert response.parsed_data.type == "search"
    assert delays == [1.0]


def test_brave_rate_limit_retry_strategy_waits_for_exhausted_quota_window() -> None:
    delay = BraveRateLimitRetryStrategy._parse_brave_rate_limit_delay(
        {
            "X-RateLimit-Remaining": "1, 0",
            "X-RateLimit-Reset": "1, 42",
        }
    )

    assert delay == 42.0


def test_brave_rate_limit_retry_strategy_ignores_windows_without_a_quota() -> None:
    # Plans without a monthly quota report a limit of 0 and 0 remaining for
    # that window; only the per-second window is actually exhausted.
    delay = BraveRateLimitRetryStrategy._parse_brave_rate_limit_delay(
        {
            "X-RateLimit-Limit": "50, 0",
            "X-RateLimit-Remaining": "0, 0",
            "X-RateLimit-Reset": "1, 1419704",
        }
    )

    assert delay == 1.0


def test_brave_rate_limit_retry_strategy_handles_organization_window() -> None:
    delay = BraveRateLimitRetryStrategy._parse_brave_rate_limit_delay(
        {
            "X-RateLimit-Limit": "50, 0, 100",
            "X-RateLimit-Remaining": "12, 0, 0",
            "X-RateLimit-Reset": "1, 1419704, 2",
        }
    )

    assert delay == 2.0


def test_sync_client_does_not_wait_out_an_exhausted_monthly_quota(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    get = SyncGetStub(
        [
            FakeResponse(
                status_code=429,
                headers={
                    "X-RateLimit-Limit": "1, 2000",
                    "X-RateLimit-Remaining": "1, 0",
                    "X-RateLimit-Reset": "1, 894172",
                },
            ),
            FakeResponse({"type": "search"}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = Brave(api_key="token", client=session)
    delays: list[float] = []
    monkeypatch.setattr("brave_api.client.time.sleep", delays.append)

    with pytest.raises(niquests.exceptions.HTTPError):
        client.web_search(WebSearchQueryParams(q="python"))

    assert delays == []
    assert len(get.calls) == 1


def test_retry_config_max_delay_can_be_disabled_or_validated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    with pytest.raises(ValueError):
        RetryConfig(max_delay_seconds=-1)

    session = niquests.Session()
    get = SyncGetStub(
        [
            FakeResponse(status_code=429, headers={"X-RateLimit-Reset": "120"}),
            FakeResponse({"type": "search"}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = Brave(
        api_key="token",
        client=session,
        retry_config=RetryConfig(max_attempts=2, max_delay_seconds=None),
    )
    delays: list[float] = []
    monkeypatch.setattr("brave_api.client.time.sleep", delays.append)

    response = client.web_search(WebSearchQueryParams(q="python"))

    assert response.parsed_data.type == "search"
    assert delays == [120.0]


async def test_async_client_does_not_wait_out_an_exhausted_monthly_quota(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.AsyncSession()
    get = AsyncGetStub(
        [
            FakeResponse(
                status_code=429,
                headers={
                    "X-RateLimit-Limit": "1, 2000",
                    "X-RateLimit-Remaining": "1, 0",
                    "X-RateLimit-Reset": "1, 894172",
                },
            ),
            FakeResponse({"type": "search"}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = AsyncBrave(api_key="token", client=session)

    with pytest.raises(niquests.exceptions.HTTPError):
        await client.web_search(WebSearchQueryParams(q="python"))

    assert len(get.calls) == 1


def test_brave_rate_limit_retry_strategy_ignores_malformed_headers() -> None:
    delay = BraveRateLimitRetryStrategy._parse_brave_rate_limit_delay(
        {
            "X-RateLimit-Remaining": "0, 1",
            "X-RateLimit-Reset": "1; 42",
        }
    )

    assert delay is None


async def test_default_async_client_retries_retryable_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.AsyncSession()
    get = AsyncGetStub(
        [FakeResponse(status_code=503), FakeResponse({"type": "search"})]
    )
    monkeypatch.setattr(session, "get", get)
    client = AsyncBrave(api_key="token", client=session)

    response = await client.web_search(WebSearchQueryParams(q="python"))

    assert response.parsed_data.type == "search"
    assert len(get.calls) == 2


async def test_async_client_can_disable_retries(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.AsyncSession()
    get = AsyncGetStub([FakeResponse(status_code=503)])
    monkeypatch.setattr(session, "get", get)
    client = AsyncBrave(api_key="token", client=session, retry_config=None)

    with pytest.raises(niquests.exceptions.HTTPError):
        await client.web_search(WebSearchQueryParams(q="python"))

    assert len(get.calls) == 1


async def test_retry_async_client_retries_retryable_status(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.AsyncSession()
    get = AsyncGetStub(
        [
            FakeResponse(status_code=503),
            FakeResponse({"type": "search"}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = AsyncBrave(
        api_key="token",
        client=session,
        retry_config=RetryConfig(
            max_attempts=2, strategy=FixedDelayRetryStrategy(delay_seconds=0.0)
        ),
    )

    response = await client.web_search(WebSearchQueryParams(q="python"))

    assert response.parsed_data.type == "search"
    assert len(get.calls) == 2


async def test_retry_async_client_retries_connection_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.AsyncSession()
    get = AsyncGetStub(
        [
            niquests.exceptions.ConnectionError("boom"),
            FakeResponse({"type": "search"}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    client = AsyncBrave(
        api_key="token",
        client=session,
        retry_config=RetryConfig(
            max_attempts=2, strategy=FixedDelayRetryStrategy(delay_seconds=0.0)
        ),
    )

    response = await client.web_search(WebSearchQueryParams(q="python"))

    assert response.parsed_data.type == "search"
    assert len(get.calls) == 2
