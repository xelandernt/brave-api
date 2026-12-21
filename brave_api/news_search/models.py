from typing import Literal

from pydantic import BaseModel, Field, field_validator

from brave_api.util import (
    validate_country_code,
    validate_freshness,
    validate_query_word_limit,
)
from brave_api.web_search.models import NewsResult, Query


class NewsSearchQueryParams(BaseModel):
    q: str = Field(..., min_length=1, max_length=400)
    search_lang: str | None = Field("en", min_length=2)
    ui_lang: str | None = Field("en-US")
    country: str | None = Field("US", min_length=2, max_length=3)
    safesearch: Literal["off", "moderate", "strict"] | None = Field("strict")
    count: int | None = Field(20, ge=1, le=50)
    offset: int | None = Field(0, ge=0, le=9)
    spellcheck: bool | None = Field(True)
    freshness: str | None = Field(None)
    goggles: list[str] | None = Field(None)
    operators: bool | None = Field(True)
    extra_snippets: bool | None = Field(
        None, description="Get up to 5 additional, alternative excerpts per result."
    )
    include_fetch_metadata: bool | None = Field(
        None, description="Include `fetched_content_timestamp` in each result."
    )
    operators_fallback: bool | None = Field(
        None,
        description=(
            "Try relaxed search operator matching first, falling back to the "
            "original results if nothing matches."
        ),
    )

    @field_validator("q")
    @classmethod
    def validate_q_word_limit(cls, v: str) -> str:
        return validate_query_word_limit(v)

    @field_validator("freshness")
    @classmethod
    def validate_freshness(cls, v: str | None) -> str | None:
        return validate_freshness(v)

    @field_validator("country")
    @classmethod
    def validate_country(cls, v: str | None) -> str | None:
        return validate_country_code(v)


class NewsSearchApiResponse(BaseModel):
    """Top-level typed response returned by `/news/search`."""

    type: Literal["news"]
    query: Query
    results: list[NewsResult] = Field(default_factory=list)
