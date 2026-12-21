from datetime import datetime, timedelta, timezone

from brave_api import AsyncBraveAdmin, BraveAdmin
from brave_api.admin import KeyListQueryParams, UsageQueryParams
from tests.conftest import live_admin


@live_admin
def test_sync_admin_me_and_key_lists() -> None:
    admin = BraveAdmin()

    me = admin.me().parsed_data
    assert me.object == "admin_key"
    assert me.id.startswith("akey_")
    assert me.status == "active"

    if "api_keys:read" in me.scopes:
        api_keys = admin.api_keys(KeyListQueryParams(limit=5)).parsed_data
        assert api_keys.object == "list"
        assert all(key.id for key in api_keys.data)

    if "admin_keys:read" in me.scopes:
        admin_keys = admin.admin_keys().parsed_data
        assert any(key.id == me.id for key in admin_keys.data)


@live_admin
def test_sync_admin_usage_returns_every_bucket_in_range() -> None:
    admin = BraveAdmin()
    if "usage:read" not in admin.me().parsed_data.scopes:
        return

    usage = admin.usage(
        UsageQueryParams(
            starting_at=datetime.now(timezone.utc) - timedelta(days=2),
            bucket_width="1d",
            group_by=["endpoint"],
        )
    ).parsed_data

    assert usage.object == "list"
    assert len(usage.data) == 3
    assert all(bucket.starting_at is not None for bucket in usage.data)


@live_admin
async def test_async_admin_me() -> None:
    admin = AsyncBraveAdmin()

    me = (await admin.me()).parsed_data

    assert me.id.startswith("akey_")
