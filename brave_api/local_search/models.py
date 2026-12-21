from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from brave_api.util import (
    validate_country_code,
    validate_location_ids,
    validate_query_word_limit,
)
from brave_api.web_search.models import (
    LocationResult,
    PostalAddress,
    Query,
    ResultReference,
    Thumbnail,
    Unit,
)


class LocationDescription(BaseModel):
    type: str = "local_description"
    id: str
    description: str | None = None


class LocalPoiSearchApiResponse(BaseModel):
    type: str = "local_pois"
    results: list[LocationResult | None] | None = None


class LocalDescriptionsSearchApiResponse(BaseModel):
    type: str = "local_descriptions"
    results: list[LocationDescription | None] | None = None


class ResolvedLocation(BaseModel):
    model_config = ConfigDict(extra="allow")

    name: str | None = None
    country: str | None = None
    coordinates: list[float] | None = None
    latitude: float | None = None
    longitude: float | None = None


class PlaceAreaResult(BaseModel):
    """A city, country, region or neighborhood matched by place search."""

    model_config = ConfigDict(extra="allow")

    type: str | None = None
    name: str | None = None
    country: str | None = None
    coordinates: list[float] | None = None
    thumbnail: Thumbnail | None = None


class PlaceAddressResult(BaseModel):
    """A street address or street matched by place search."""

    model_config = ConfigDict(extra="allow")

    type: str | None = None
    name: str | None = None
    coordinates: list[float] | None = None
    pois: list[LocationResult] | None = None
    pois_nearby: list[LocationResult] | None = None
    zoom_level: int | None = None
    distance: Unit | None = None
    postal_address: PostalAddress | None = None


class PlaceSearchApiResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    type: str = "locations"
    query: Query | None = None
    results: list[LocationResult] | None = None
    cities: list[PlaceAreaResult] | None = None
    countries: list[PlaceAreaResult] | None = None
    regions: list[PlaceAreaResult] | None = None
    neighborhoods: list[PlaceAreaResult] | None = None
    addresses: list[PlaceAddressResult] | None = None
    streets: list[PlaceAddressResult] | None = None
    mixed: list[ResultReference] | None = None
    location: ResolvedLocation | None = None
    resolved_location: ResolvedLocation | None = None


class LocalSearchQueryParams(BaseModel):
    """
    Validated query parameters for `/local/pois`.

    The `ids` values come from location entries returned by web search.
    """

    ids: list[str] = Field(
        ...,
        min_length=1,
        max_length=20,
        description="List of 1 to 20 non-empty unique location IDs.",
    )
    search_lang: str | None = Field(
        "en",
        min_length=2,
        description="2+ character language code. See language codes list.",
    )
    ui_lang: str | None = Field(
        "en-US",
        description="Format <language_code>-<country_code> (see RFC9110 and UI language codes list).",
    )
    units: str | None = Field(
        None,
        pattern="^(metric|imperial)$",
        description="Measurement units: metric, imperial.",
    )

    @field_validator("ids")
    @classmethod
    def validate_ids(cls, value: list[str]) -> list[str]:
        return validate_location_ids(value)


class LocalDescriptionsQueryParams(BaseModel):
    """Validated query parameters for `/local/descriptions`."""

    ids: list[str] = Field(
        ...,
        min_length=1,
        max_length=20,
        description="List of 1 to 20 non-empty unique location IDs.",
    )

    @field_validator("ids")
    @classmethod
    def validate_ids(cls, value: list[str]) -> list[str]:
        return validate_location_ids(value)


class PlaceSearchQueryParams(BaseModel):
    """Validated query parameters for `/local/place_search`."""

    q: str | None = Field(
        None,
        max_length=400,
        description=(
            "Query string to search for points of interest. Omit or pass an empty "
            "string to explore general places in the given area."
        ),
    )
    latitude: float | None = Field(
        None,
        ge=-90,
        le=90,
        description="Latitude of the geographical coordinates.",
    )
    longitude: float | None = Field(
        None,
        ge=-180,
        le=180,
        description="Longitude of the geographical coordinates.",
    )
    location: str | None = Field(
        None,
        min_length=1,
        description="Location string used instead of latitude and longitude.",
    )
    radius: float | None = Field(
        None,
        ge=0,
        description=(
            "Search radius bias around the given coordinates, in meters. Results "
            "closer to the coordinates are preferred; it is not a hard cut-off."
        ),
    )
    count: int | None = Field(
        20,
        ge=1,
        le=100,
        description="Number of results to return (max 100).",
    )
    country: str | None = Field(
        "US",
        min_length=2,
        max_length=3,
        description="2 character country code used to scope the search, or ALL.",
    )
    search_lang: str | None = Field(
        "en",
        min_length=2,
        description="2+ character language code for the result language.",
    )
    ui_lang: str | None = Field(
        "en-US",
        description="Preferred UI language in the response.",
    )
    units: str | None = Field(
        "metric",
        pattern="^(metric|imperial)$",
        description="Measurement units: metric or imperial.",
    )
    safesearch: str | None = Field(
        "strict",
        pattern="^(off|moderate|strict)$",
        description="Adult content filter: off, moderate, strict.",
    )
    spellcheck: bool | None = Field(
        True,
        description="Whether to apply spellcheck before executing the search.",
    )
    geoloc: str | None = Field(
        None,
        description="Optional geolocation token used to refine results.",
    )

    @field_validator("q")
    @classmethod
    def validate_q_word_limit(cls, value: str | None) -> str | None:
        if value in (None, ""):
            return value
        return validate_query_word_limit(value)

    @field_validator("country")
    @classmethod
    def validate_country(cls, value: str | None) -> str | None:
        return validate_country_code(value)

    @model_validator(mode="after")
    def validate_area_parameters(self) -> PlaceSearchQueryParams:
        has_latitude = self.latitude is not None
        has_longitude = self.longitude is not None

        if has_latitude != has_longitude:
            raise ValueError("latitude and longitude must be provided together")
        if not self.location and not has_latitude:
            raise ValueError(
                "Either location or both latitude and longitude are required"
            )
        return self
