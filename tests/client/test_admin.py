from datetime import datetime, timezone

import niquests
import pytest
from pydantic import ValidationError

from brave_api import AsyncBraveAdmin, BraveAdmin
from brave_api.admin import KeyListQueryParams, UsageQueryParams
from tests.client.fakes import AsyncGetStub, FakeResponse, SyncGetStub

ME_PAYLOAD: dict[str, object] = {
    "object": "admin_key",
    "id": "akey_example",
    "name": "Warehouse sync",
    "scopes": ["usage:read"],
    "status": "active",
    "expires_at": "2027-02-09T23:09:34Z",
    "organization": {"name": "Acme Search"},
}
USAGE_PAYLOAD: dict[str, object] = {
    "object": "list",
    "data": [
        {
            "object": "usage_bucket",
            "starting_at": "2026-12-01T00:00:00Z",
            "ending_at": "2026-12-02T00:00:00Z",
            "results": [{"endpoint": "web", "requests": 12, "queries": 12}],
        },
        {
            "object": "usage_bucket",
            "starting_at": "2026-12-02T00:00:00Z",
            "ending_at": "2026-12-03T00:00:00Z",
            "results": [],
        },
    ],
    "api_keys": {"skey_1": {"name": "Prod", "hint": "abcd", "status": "active"}},
    "plans": {
        "plan_1": {
            "name": "Search",
            "billing_model": "metered_postpaid",
            "billed_on": ["requests"],
        }
    },
    "has_more": True,
    "next_page": "cursor",
    "data_refreshed_at": "2026-12-03T00:05:00Z",
}


def test_sync_admin_client_uses_bearer_auth_and_admin_base_url(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = niquests.Session()
    get = SyncGetStub(
        [
            FakeResponse(ME_PAYLOAD),
            FakeResponse(USAGE_PAYLOAD),
            FakeResponse(
                {
                    "object": "list",
                    "data": [
                        {
                            "object": "api_key",
                            "id": "skey_1",
                            "kind": "api_key",
                            "hint": "abcd",
                            "status": "active",
                            "plan": {
                                "id": "plan_1",
                                "name": "Search",
                                "billing_model": "metered_postpaid",
                                "billed_on": ["requests"],
                            },
                        }
                    ],
                    "has_more": False,
                    "next_page": None,
                }
            ),
            FakeResponse({"object": "list", "data": [], "has_more": False}),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    admin = BraveAdmin(api_key="admin-token", client=session)

    me = admin.me().parsed_data
    usage = admin.usage(
        UsageQueryParams(
            starting_at=datetime(2026, 12, 1, tzinfo=timezone.utc),
            bucket_width="1d",
            group_by=["endpoint"],
        ),
        api_version="2026-12-07",
    ).parsed_data
    api_keys = admin.api_keys(KeyListQueryParams(limit=10)).parsed_data
    admin_keys = admin.admin_keys().parsed_data

    assert me.organization is not None
    assert me.organization.name == "Acme Search"
    assert me.scopes == ["usage:read"]
    assert usage.has_more is True
    assert usage.data[0].results[0].requests == 12
    assert usage.data[1].results == []
    assert usage.api_keys["skey_1"].name == "Prod"
    assert usage.plans["plan_1"].billed_on == ["requests"]
    assert api_keys.data[0].plan is not None
    assert api_keys.data[0].plan.name == "Search"
    assert admin_keys.data == []

    urls = [call["url"] for call in get.calls]
    assert urls == [
        "https://api.search.brave.com/admin/v1/me",
        "https://api.search.brave.com/admin/v1/usage",
        "https://api.search.brave.com/admin/v1/api_keys",
        "https://api.search.brave.com/admin/v1/admin_keys",
    ]
    for call in get.calls:
        headers = call["headers"]
        assert headers is not None
        assert headers["Authorization"] == "Bearer admin-token"
        assert "X-Subscription-Token" not in headers
    usage_call = get.calls[1]
    assert usage_call["headers"] is not None
    assert usage_call["headers"]["Api-Version"] == "2026-12-07"
    assert usage_call["params"] == {
        "starting_at": "2026-12-01T00:00:00+00:00",
        "bucket_width": "1d",
        "group_by": ["endpoint"],
    }
    assert get.calls[2]["params"] == {"limit": "10"}
    assert get.calls[0]["params"] == {}


def test_admin_client_reads_its_own_environment_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("BRAVE_API_KEY", "search-token")
    monkeypatch.delenv("BRAVE_ADMIN_API_KEY", raising=False)
    session = niquests.Session()
    get = SyncGetStub([FakeResponse(ME_PAYLOAD)])
    monkeypatch.setattr(session, "get", get)
    admin = BraveAdmin(client=session)

    with pytest.raises(ValueError, match="BRAVE_ADMIN_API_KEY"):
        admin.me()

    monkeypatch.setenv("BRAVE_ADMIN_API_KEY", "admin-token")
    admin.me()

    headers = get.calls[0]["headers"]
    assert headers is not None
    assert headers["Authorization"] == "Bearer admin-token"


def test_usage_query_requires_a_utc_offset() -> None:
    with pytest.raises(ValidationError):
        UsageQueryParams.model_validate({"starting_at": "2026-12-01T00:00:00"})

    params = UsageQueryParams.model_validate({"starting_at": "2026-12-01T00:00:00Z"})
    assert params.starting_at.tzinfo is not None


async def test_async_admin_client_methods(monkeypatch: pytest.MonkeyPatch) -> None:
    session = niquests.AsyncSession()
    get = AsyncGetStub(
        [
            FakeResponse(ME_PAYLOAD),
            FakeResponse(USAGE_PAYLOAD),
            FakeResponse({"object": "list", "data": [], "has_more": False}),
            FakeResponse(
                {
                    "object": "list",
                    "data": [{"object": "admin_key", "id": "akey_1", "scopes": []}],
                    "has_more": False,
                }
            ),
        ]
    )
    monkeypatch.setattr(session, "get", get)
    admin = AsyncBraveAdmin(api_key="admin-token", client=session)

    me = await admin.me()
    usage = await admin.usage(
        UsageQueryParams.model_validate({"starting_at": "2026-12-01T00:00:00Z"})
    )
    api_keys = await admin.api_keys()
    admin_keys = await admin.admin_keys(KeyListQueryParams(include_deleted=True))

    assert me.parsed_data.id == "akey_example"
    assert usage.parsed_data.next_page == "cursor"
    assert api_keys.parsed_data.data == []
    assert admin_keys.parsed_data.data[0].id == "akey_1"
    assert get.calls[3]["params"] == {"include_deleted": "true"}
    assert get.calls[3]["url"].endswith("/admin/v1/admin_keys")
    headers = get.calls[0]["headers"]
    assert headers is not None
    assert headers["Authorization"] == "Bearer admin-token"
