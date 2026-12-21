from __future__ import annotations

from collections.abc import Collection
from typing import Final, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

LOCATION_HEADER_NAMES: Final[dict[str, str]] = {
    "lat": "X-Loc-Lat",
    "long": "X-Loc-Long",
    "timezone": "X-Loc-Timezone",
    "city": "X-Loc-City",
    "state": "X-Loc-State",
    "state_name": "X-Loc-State-Name",
    "country": "X-Loc-Country",
    "postal_code": "X-Loc-Postal-Code",
}


class Location(BaseModel):
    """
    The client's location, sent to Brave as `X-Loc-*` request headers.

    Brave uses it to return locally relevant results. Every field is optional;
    only the ones you set are sent. Instances are immutable and reject unknown
    field names, so a typo cannot silently drop the location.
    """

    model_config = ConfigDict(extra="forbid", frozen=True, str_strip_whitespace=True)

    lat: Optional[float] = Field(
        None, ge=-90, le=90, description="Latitude in degrees."
    )
    long: Optional[float] = Field(
        None, ge=-180, le=180, description="Longitude in degrees."
    )
    timezone: Optional[str] = Field(
        None, min_length=1, description="IANA timezone, e.g. America/New_York."
    )
    city: Optional[str] = Field(None, min_length=1, description="Generic city name.")
    state: Optional[str] = Field(
        None,
        min_length=1,
        max_length=3,
        description="State or region code (first-level ISO 3166-2 subdivision).",
    )
    state_name: Optional[str] = Field(
        None, min_length=1, description="State or region name."
    )
    country: Optional[str] = Field(
        None,
        min_length=2,
        max_length=2,
        description="Two letter country code (ISO 3166-1 alpha-2).",
    )
    postal_code: Optional[str] = Field(None, min_length=1, description="Postal code.")

    @field_validator(
        "timezone", "city", "state", "state_name", "country", "postal_code"
    )
    @classmethod
    def validate_header_safe(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return value
        try:
            value.encode("latin-1")
        except UnicodeEncodeError as error:
            raise ValueError(
                "Location values are sent as HTTP headers, which Brave reads as "
                "latin-1 (ISO-8859-1); use a transliteration for other characters"
            ) from error
        if "\r" in value or "\n" in value:
            raise ValueError("Location values cannot contain line breaks")
        return value

    @model_validator(mode="after")
    def validate_coordinates_are_paired(self) -> Location:
        if (self.lat is None) != (self.long is None):
            raise ValueError("lat and long must be provided together")
        return self

    def to_headers(self, fields: Collection[str] | None = None) -> dict[str, str]:
        """Return the `X-Loc-*` headers for the fields that are set.

        `fields` limits the output to the given field names, for endpoints that
        accept only some of the location headers.
        """
        headers: dict[str, str] = {}
        for name, value in self.model_dump(exclude_none=True).items():
            if fields is not None and name not in fields:
                continue
            headers[LOCATION_HEADER_NAMES[name]] = str(value)
        return headers
