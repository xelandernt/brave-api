from pydantic import BaseModel, ConfigDict, Field

from brave_api.web_search.models import Thumbnail


class SummarizerQueryParams(BaseModel):
    """Shared query parameters for Brave summarizer endpoints."""

    key: str = Field(..., min_length=1)
    inline_references: bool | None = Field(None)
    entity_info: bool | None = Field(None)


class SummarizerEntityInfoQueryParams(BaseModel):
    """Query parameters for `/summarizer/entity_info`."""

    key: str = Field(..., min_length=1)
    entity: str | None = Field(None)


class SummarizerToken(BaseModel):
    """A typed summary token block."""

    model_config = ConfigDict(extra="allow")

    type: str | None = None
    data: object = None


class SummarizerReference(BaseModel):
    """A source reference attached to summary output."""

    model_config = ConfigDict(extra="allow")

    title: str | None = None
    url: str | None = None
    description: str | None = None
    index: int | None = None


class SummarizerImage(BaseModel):
    """An enrichment image returned by Brave summarizer."""

    model_config = ConfigDict(extra="allow")

    url: str | None = None
    src: str | None = None
    title: str | None = None
    thumbnail: Thumbnail | None = None


class SummarizerQAPair(BaseModel):
    """A question/answer enrichment pair."""

    model_config = ConfigDict(extra="allow")

    question: str | None = None
    answer: str | None = None


class SummarizerEntity(BaseModel):
    """Entity metadata returned by Brave summarizer."""

    model_config = ConfigDict(extra="allow")

    name: str | None = None
    type: str | None = None
    wikidata_id: str | None = None
    description: str | None = None
    thumbnail: Thumbnail | None = None


class SummarizerEnrichments(BaseModel):
    """Additional summarizer enrichments such as images and references."""

    model_config = ConfigDict(extra="allow")

    raw_summary: str | None = None
    images: list[SummarizerImage] | None = None
    qa_pairs: list[SummarizerQAPair] | None = None
    entity_details: list[SummarizerEntity] | None = None
    references: list[SummarizerReference] | None = None


class SummarizerFollowup(BaseModel):
    """A follow-up suggestion returned by Brave summarizer."""

    model_config = ConfigDict(extra="allow")

    question: str | None = None
    key: str | None = None


class SummarizerBaseResponse(BaseModel):
    """
    Flexible base response for Brave summarizer endpoints.

    The summarizer docs describe a shared set of fields including `status`,
    `title`, `summary`, `enrichments`, `followups`, and `entities_info`.
    """

    model_config = ConfigDict(extra="allow")

    status: str | None = None
    title: str | None = None
    key: str | None = None
    summary: str | list[SummarizerToken] | None = None
    enrichments: SummarizerEnrichments | None = None
    followups: list[str | SummarizerFollowup] | None = None
    entities_info: list[SummarizerEntity] | None = None
    references: list[SummarizerReference] | None = None


class SummarizerSearchApiResponse(SummarizerBaseResponse):
    """Typed response returned by `/summarizer/search`."""


class SummarizerSummaryApiResponse(SummarizerBaseResponse):
    """Typed response returned by `/summarizer/summary`."""


class SummarizerTitleApiResponse(BaseModel):
    """Typed response returned by `/summarizer/title`."""

    model_config = ConfigDict(extra="allow")

    status: str | None = None
    key: str | None = None
    title: str | None = None


class SummarizerEnrichmentsApiResponse(BaseModel):
    """Typed response returned by `/summarizer/enrichments`."""

    model_config = ConfigDict(extra="allow")

    status: str | None = None
    key: str | None = None
    enrichments: SummarizerEnrichments | None = None


class SummarizerFollowupsApiResponse(BaseModel):
    """Typed response returned by `/summarizer/followups`."""

    model_config = ConfigDict(extra="allow")

    status: str | None = None
    key: str | None = None
    followups: list[str | SummarizerFollowup] | None = None


class SummarizerEntityInfoApiResponse(BaseModel):
    """Typed response returned by `/summarizer/entity_info`."""

    model_config = ConfigDict(extra="allow")

    status: str | None = None
    key: str | None = None
    entities_info: list[SummarizerEntity] | None = None
    entity: SummarizerEntity | None = None


class SummarizerStreamingEvent(BaseModel):
    """A single parsed line from the summarizer streaming endpoint."""

    raw: str
    event: str | None = None
    text: str | None = None
    payload_json: dict[str, object] | None = None
