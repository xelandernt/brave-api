from typing import Literal, Optional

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
    country: Optional[str] = Field(
        "US",
        min_length=2,
        max_length=3,
        description="2 character country code or ALL for worldwide results.",
    )
    search_lang: Optional[str] = Field(
        "en",
        min_length=2,
        max_length=10,
        description="Language code, defaults to 'en'.",
    )
    count: Optional[int] = Field(
        50,
        ge=1,
        le=200,
        description="Number of results returned, defaults to 50, max 200.",
    )
    safesearch: Optional[Literal["off", "strict"]] = Field(
        "strict",
        description="Filters search results for adult content ('off', 'strict').",
    )
    spellcheck: Optional[bool] = Field(
        True, description="Whether to spellcheck the provided query."
    )

    @field_validator("q")
    @classmethod
    def q_max_words(cls, v: str) -> str:
        return validate_query_word_limit(v)

    @field_validator("country")
    @classmethod
    def country_code_length(cls, v: Optional[str]) -> Optional[str]:
        return validate_country_code(v)


class ImageThumbnail(BaseModel):
    src: Optional[str] = None
    original: Optional[str] = None
    width: Optional[int] = None
    height: Optional[int] = None


class ImageProperties(BaseModel):
    url: Optional[str] = None
    placeholder: Optional[str] = None
    height: Optional[int] = None
    width: Optional[int] = None


class ImageSearchQuery(BaseModel):
    original: str
    altered: Optional[str] = None
    spellcheck_off: Optional[bool] = None
    show_strict_warning: Optional[bool] = None


class ImageResult(BaseModel):
    type: str = "image_result"
    title: Optional[str] = None
    url: Optional[str] = None
    source: Optional[str] = None
    page_fetched: Optional[str] = None
    thumbnail: Optional[ImageThumbnail] = None
    properties: Optional[ImageProperties] = None
    meta_url: Optional[MetaUrl] = None
    confidence: Optional[str] = Field(
        None, description="Relevance confidence: low, medium or high."
    )


class ImageSearchExtra(BaseModel):
    might_be_offensive: bool = False


class ImageSearchApiResponse(BaseModel):
    """Top-level typed response returned by `/images/search`."""

    type: Literal["images"]
    query: ImageSearchQuery
    results: list[ImageResult]
    extra: Optional[ImageSearchExtra] = None
