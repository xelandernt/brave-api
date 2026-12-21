from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class RichResponseCallbackInfo(BaseModel):
    model_config = ConfigDict(extra="allow")

    vertical: str | None = None
    callback_key: str | None = None
    callback_status: str | None = None
    search_lang: str | None = None


class RichSearchResult(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str | None = None
    subtype: str | None = None
    language: str | None = None
    provider: dict[str, object] | None = None
    title: str | None = None
    description: str | None = None
    url: str | None = None


class RichSearchApiResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str = "rich"
    results: list[RichSearchResult] | None = None
    response_callback_info: RichResponseCallbackInfo | None = None


class RichSearchQueryParams(BaseModel):
    """Validated query parameters for `/web/rich`."""

    callback_key: str = Field(
        ...,
        min_length=1,
        description="Callback key returned by web search rich hints.",
    )
