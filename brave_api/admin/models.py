from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional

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
    ending_at: Optional[AwareDatetime] = Field(
        None,
        description=(
            "End of the range, with a UTC offset. Rounded up to the bucket "
            "width and capped at now (the default)."
        ),
    )
    bucket_width: Optional[BucketWidth] = Field(
        None, description="Bucket size: 1h, 1d (default) or 1mo."
    )
    group_by: Optional[list[UsageGroup]] = Field(
        None,
        description="Split each bucket by these; without it a bucket has one total.",
    )
    api_key_ids: Optional[list[str]] = Field(
        None, description="Only count usage of these API keys."
    )
    endpoints: Optional[list[str]] = Field(
        None,
        description="Endpoint names as in Brave's docs, e.g. web, news, llm_context.",
    )
    plan_ids: Optional[list[str]] = Field(
        None, description="Only count usage on these plans."
    )
    limit: Optional[int] = Field(
        None,
        ge=1,
        description=(
            "Buckets per page for 1h / 1d / 1mo: default 24 / 7 / 3, at most "
            "168 / 31 / 12."
        ),
    )
    page: Optional[str] = Field(
        None, max_length=256, description="`next_page` of the previous page."
    )

    @field_serializer("starting_at", "ending_at")
    def serialize_datetime(self, value: Optional[datetime]) -> Optional[str]:
        return None if value is None else value.isoformat()


class KeyListQueryParams(BaseModel):
    """Query parameters for `/admin/v1/api_keys` and `/admin/v1/admin_keys`."""

    include_deleted: Optional[bool] = Field(None, description="Also list deleted keys.")
    limit: Optional[int] = Field(
        None, ge=1, le=1000, description="Keys per page (default 100, max 1000)."
    )
    page: Optional[str] = Field(
        None, max_length=256, description="`next_page` of the previous page."
    )


class UsageResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    api_key_id: Optional[str] = None
    endpoint: Optional[str] = None
    plan_id: Optional[str] = None
    requests: Optional[int] = None
    queries: Optional[int] = None
    input_tokens: Optional[int] = None
    output_tokens: Optional[int] = None


class UsageBucket(BaseModel):
    model_config = ConfigDict(extra="allow")

    object: str = "usage_bucket"
    starting_at: Optional[datetime] = None
    ending_at: Optional[datetime] = None
    results: list[UsageResult] = Field(default_factory=list)


class UsageApiKeyInfo(BaseModel):
    """Details of an API key referenced by id in usage results."""

    model_config = ConfigDict(extra="allow")

    name: Optional[str] = None
    hint: Optional[str] = None
    status: Optional[str] = None


class UsagePlanInfo(BaseModel):
    """Details of a plan referenced by id in usage results."""

    model_config = ConfigDict(extra="allow")

    name: Optional[str] = None
    billing_model: Optional[str] = None
    billed_on: Optional[list[str]] = None


class UsagePage(BaseModel):
    """Typed response returned by `/admin/v1/usage`."""

    model_config = ConfigDict(extra="allow")

    object: str = "list"
    data: list[UsageBucket] = Field(default_factory=list)
    api_keys: dict[str, UsageApiKeyInfo] = Field(default_factory=dict)
    plans: dict[str, UsagePlanInfo] = Field(default_factory=dict)
    has_more: bool = False
    next_page: Optional[str] = None
    data_refreshed_at: Optional[datetime] = None


class ApiKeyPlan(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    name: Optional[str] = None
    billing_model: Optional[str] = None
    billed_on: Optional[list[str]] = None


class ApiKeyItem(BaseModel):
    """A search API key. The secret itself is never returned."""

    model_config = ConfigDict(extra="allow")

    object: str = "api_key"
    id: str
    kind: Optional[str] = None
    name: Optional[str] = None
    hint: Optional[str] = None
    status: Optional[str] = None
    plan: Optional[ApiKeyPlan] = None
    calls: Optional[JsonObject] = None
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    created_by_name: Optional[str] = None
    created_at: Optional[datetime] = None


class ApiKeyPage(BaseModel):
    """Typed response returned by `/admin/v1/api_keys`."""

    model_config = ConfigDict(extra="allow")

    object: str = "list"
    data: list[ApiKeyItem] = Field(default_factory=list)
    has_more: bool = False
    next_page: Optional[str] = None


class AdminKeyItem(BaseModel):
    """An admin API key. The secret itself is never returned."""

    model_config = ConfigDict(extra="allow")

    object: str = "admin_key"
    id: str
    name: Optional[str] = None
    hint: Optional[str] = None
    status: Optional[str] = None
    scopes: list[str] = Field(default_factory=list)
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    created_by_name: Optional[str] = None
    created_at: Optional[datetime] = None


class AdminKeyPage(BaseModel):
    """Typed response returned by `/admin/v1/admin_keys`."""

    model_config = ConfigDict(extra="allow")

    object: str = "list"
    data: list[AdminKeyItem] = Field(default_factory=list)
    has_more: bool = False
    next_page: Optional[str] = None


class AdminKeyOrganization(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: Optional[str] = None


class AdminKeyMe(BaseModel):
    """Typed response returned by `/admin/v1/me`: the calling admin key."""

    model_config = ConfigDict(extra="allow")

    object: str = "admin_key"
    id: str
    name: Optional[str] = None
    scopes: list[str] = Field(default_factory=list)
    status: Optional[str] = None
    expires_at: Optional[datetime] = None
    organization: Optional[AdminKeyOrganization] = None
