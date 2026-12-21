from typing import List, Literal, Optional

from pydantic import BaseModel, Field, field_validator

from brave_api.util import (
    validate_country_code,
    validate_freshness,
    validate_query_word_limit,
)
from brave_api.web_search.models import (
    Query,
    VideoResult,
)


class VideoSearchQueryParams(BaseModel):
    q: str = Field(..., min_length=1, max_length=400)
    search_lang: Optional[str] = Field("en", min_length=2)
    ui_lang: Optional[str] = Field("en-US")
    country: Optional[str] = Field("US", min_length=2, max_length=3)
    safesearch: Optional[Literal["off", "moderate", "strict"]] = Field("moderate")
    count: Optional[int] = Field(20, ge=1, le=50)
    offset: Optional[int] = Field(0, ge=0, le=9)
    spellcheck: Optional[bool] = Field(True)
    freshness: Optional[str] = Field(None)
    operators: Optional[bool] = Field(True)
    include_fetch_metadata: Optional[bool] = Field(
        None, description="Include `fetched_content_timestamp` in each result."
    )
    operators_fallback: Optional[bool] = Field(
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
    def validate_freshness(cls, v: Optional[str]) -> Optional[str]:
        return validate_freshness(v)

    @field_validator("country")
    @classmethod
    def validate_country(cls, v: Optional[str]) -> Optional[str]:
        return validate_country_code(v)


class VideoSearchExtra(BaseModel):
    might_be_offensive: bool = False


class VideoSearchApiResponse(BaseModel):
    """Top-level typed response returned by `/videos/search`."""

    type: Literal["videos"]
    query: Query
    results: List[VideoResult] = Field(default_factory=list)
    extra: Optional[VideoSearchExtra] = None
