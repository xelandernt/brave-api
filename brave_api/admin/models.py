from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, field_serializer

BucketWidth = Literal["1h", "1d", "1mo"]
UsageGroup = Literal["api_key_id", "endpoint", "plan_id"]
# Several models below have a field called `object`, which would shadow the
# builtin inside their class bodies.
JsonObject = dict[str, object]


class EmptyQueryParams(BaseModel):
    """Query parameters for endpoints that take none."""


class UsageQueryParams(BaseModel):
    """Query parameters for `/admin/v1/usage`."""

    starting_at: AwareDatetime = Field(
        ...,
        description=(
            "Start of the first bucket, with a UTC offset. Rounded down to the "
            "bucket width and at most 12 months back."
        ),
    )
    ending_at: AwareDatetime | None = Field(
        None,
        description=(
            "End of the range, with a UTC offset. Rounded up to the bucket "
            "width and capped at now (the default)."
        ),
    )
    bucket_width: BucketWidth | None = Field(
        None, description="Bucket size: 1h, 1d (default) or 1mo."
    )
    group_by: list[UsageGroup] | None = Field(
        None,
        description="Split each bucket by these; without it a bucket has one total.",
    )
    api_key_ids: list[str] | None = Field(
        None, description="Only count usage of these API keys."
    )
    endpoints: list[str] | None = Field(
        None,
        description="Endpoint names as in Brave's docs, e.g. web, news, llm_context.",
    )
    plan_ids: list[str] | None = Field(
        None, description="Only count usage on these plans."
    )
    limit: int | None = Field(
        None,
        ge=1,
        description=(
            "Buckets per page for 1h / 1d / 1mo: default 24 / 7 / 3, at most "
            "168 / 31 / 12."
        ),
    )
    page: str | None = Field(
        None, max_length=256, description="`next_page` of the previous page."
    )

    @field_serializer("starting_at", "ending_at")
    def serialize_datetime(self, value: datetime | None) -> str | None:
        return None if value is None else value.isoformat()


class KeyListQueryParams(BaseModel):
    """Query parameters for `/admin/v1/api_keys` and `/admin/v1/admin_keys`."""

    include_deleted: bool | None = Field(None, description="Also list deleted keys.")
    limit: int | None = Field(
        None, ge=1, le=1000, description="Keys per page (default 100, max 1000)."
    )
    page: str | None = Field(
        None, max_length=256, description="`next_page` of the previous page."
    )


class UsageResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    api_key_id: str | None = None
    endpoint: str | None = None
    plan_id: str | None = None
    requests: int | None = None
    queries: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None


class UsageBucket(BaseModel):
    model_config = ConfigDict(extra="allow")

    object: str = "usage_bucket"
    starting_at: datetime | None = None
    ending_at: datetime | None = None
    results: list[UsageResult] = Field(default_factory=list)


class UsageApiKeyInfo(BaseModel):
    """Details of an API key referenced by id in usage results."""

    model_config = ConfigDict(extra="allow")

    name: str | None = None
    hint: str | None = None
    status: str | None = None


class UsagePlanInfo(BaseModel):
    """Details of a plan referenced by id in usage results."""

    model_config = ConfigDict(extra="allow")

    name: str | None = None
    billing_model: str | None = None
    billed_on: list[str] | None = None


class UsagePage(BaseModel):
    """Typed response returned by `/admin/v1/usage`."""

    model_config = ConfigDict(extra="allow")

    object: str = "list"
    data: list[UsageBucket] = Field(default_factory=list)
    api_keys: dict[str, UsageApiKeyInfo] = Field(default_factory=dict)
    plans: dict[str, UsagePlanInfo] = Field(default_factory=dict)
    has_more: bool = False
    next_page: str | None = None
    data_refreshed_at: datetime | None = None


class ApiKeyPlan(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    name: str | None = None
    billing_model: str | None = None
    billed_on: list[str] | None = None


class ApiKeyItem(BaseModel):
    """A search API key. The secret itself is never returned."""

    model_config = ConfigDict(extra="allow")

    object: str = "api_key"
    id: str
    kind: str | None = None
    name: str | None = None
    hint: str | None = None
    status: str | None = None
    plan: ApiKeyPlan | None = None
    calls: JsonObject | None = None
    expires_at: datetime | None = None
    last_used_at: datetime | None = None
    created_by_name: str | None = None
    created_at: datetime | None = None


class ApiKeyPage(BaseModel):
    """Typed response returned by `/admin/v1/api_keys`."""

    model_config = ConfigDict(extra="allow")

    object: str = "list"
    data: list[ApiKeyItem] = Field(default_factory=list)
    has_more: bool = False
    next_page: str | None = None


class AdminKeyItem(BaseModel):
    """An admin API key. The secret itself is never returned."""

    model_config = ConfigDict(extra="allow")

    object: str = "admin_key"
    id: str
    name: str | None = None
    hint: str | None = None
    status: str | None = None
    scopes: list[str] = Field(default_factory=list)
    expires_at: datetime | None = None
    last_used_at: datetime | None = None
    created_by_name: str | None = None
    created_at: datetime | None = None


class AdminKeyPage(BaseModel):
    """Typed response returned by `/admin/v1/admin_keys`."""

    model_config = ConfigDict(extra="allow")

    object: str = "list"
    data: list[AdminKeyItem] = Field(default_factory=list)
    has_more: bool = False
    next_page: str | None = None


class AdminKeyOrganization(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str | None = None


class AdminKeyMe(BaseModel):
    """Typed response returned by `/admin/v1/me`: the calling admin key."""

    model_config = ConfigDict(extra="allow")

    object: str = "admin_key"
    id: str
    name: str | None = None
    scopes: list[str] = Field(default_factory=list)
    status: str | None = None
    expires_at: datetime | None = None
    organization: AdminKeyOrganization | None = None
