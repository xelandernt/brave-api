from typing import Literal

from pydantic import BaseModel, Field, field_validator

from brave_api.util import validate_country_code, validate_query_word_limit
from brave_api.web_search.models import MetaUrl


class ImageSearchAPIParams(BaseModel):
    q: str = Field(
        ...,
        min_length=1,
        max_length=400,
        description="The user's search query term. Maximum of 400 characters and 50 words.",
    )
    country: str | None = Field(
        "US",
        min_length=2,
        max_length=3,
        description="2 character country code or ALL for worldwide results.",
    )
    search_lang: str | None = Field(
        "en",
        min_length=2,
        max_length=10,
        description="Language code, defaults to 'en'.",
    )
    count: int | None = Field(
        50,
        ge=1,
        le=200,
        description="Number of results returned, defaults to 50, max 200.",
    )
    safesearch: Literal["off", "strict"] | None = Field(
        "strict",
        description="Filters search results for adult content ('off', 'strict').",
    )
    spellcheck: bool | None = Field(
        True, description="Whether to spellcheck the provided query."
    )

    @field_validator("q")
    @classmethod
    def q_max_words(cls, v: str) -> str:
        return validate_query_word_limit(v)

    @field_validator("country")
    @classmethod
    def country_code_length(cls, v: str | None) -> str | None:
        return validate_country_code(v)


class ImageThumbnail(BaseModel):
    src: str | None = None
    original: str | None = None
    width: int | None = None
    height: int | None = None


class ImageProperties(BaseModel):
    url: str | None = None
    placeholder: str | None = None
    height: int | None = None
    width: int | None = None


class ImageSearchQuery(BaseModel):
    original: str
    altered: str | None = None
    spellcheck_off: bool | None = None
    show_strict_warning: bool | None = None


class ImageResult(BaseModel):
    type: str = "image_result"
    title: str | None = None
    url: str | None = None
    source: str | None = None
    page_fetched: str | None = None
    thumbnail: ImageThumbnail | None = None
    properties: ImageProperties | None = None
    meta_url: MetaUrl | None = None
    confidence: str | None = Field(
        None, description="Relevance confidence: low, medium or high."
    )


class ImageSearchExtra(BaseModel):
    might_be_offensive: bool = False


class ImageSearchApiResponse(BaseModel):
    """Top-level typed response returned by `/images/search`."""

    type: Literal["images"]
    query: ImageSearchQuery
    results: list[ImageResult]
    extra: ImageSearchExtra | None = None
