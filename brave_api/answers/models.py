from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AnswersWebSearchOptions(BaseModel):
    """Optional search controls used by the answers API."""

    model_config = ConfigDict(extra="allow")

    country: str | None = Field(None, min_length=2, max_length=2)
    language: str | None = Field(None, min_length=2)
    safesearch: str | None = Field(None, pattern="^(off|moderate|strict)$")
    enable_entities: bool | None = Field(None)
    enable_citations: bool | None = Field(None)
    enable_research: bool | None = Field(None)
    research_allow_thinking: bool | None = Field(None)
    research_maximum_number_of_tokens_per_query: int | None = Field(None, ge=1)
    research_maximum_number_of_queries: int | None = Field(None, ge=1)
    research_maximum_number_of_iterations: int | None = Field(None, ge=1)
    research_maximum_number_of_seconds: int | None = Field(None, ge=1)
    research_maximum_number_of_results_per_query: int | None = Field(None, ge=1)


class AnswersInputMessage(BaseModel):
    """A single chat message sent to the answers API."""

    model_config = ConfigDict(extra="allow")

    role: str = Field(..., min_length=1)
    content: str | list[dict[str, object]]


class AnswersRequest(AnswersWebSearchOptions):
    """Request body for `/chat/completions`."""

    model_config = ConfigDict(extra="allow")

    messages: list[AnswersInputMessage] = Field(..., min_length=1)
    model: Literal["brave", "brave-pro"] | None = None
    max_completion_tokens: int | None = Field(None, ge=1)
    metadata: dict[str, object] | None = None
    seed: int | None = None
    stream: bool | None = None
    web_search_options: AnswersWebSearchOptions | None = None


class AnswersOutputMessage(BaseModel):
    """A chat completion message returned by the answers API."""

    model_config = ConfigDict(extra="allow")

    role: str | None = None
    content: str | list[dict[str, object]] | None = None


class AnswersDelta(BaseModel):
    """A streamed delta chunk returned by the answers API."""

    model_config = ConfigDict(extra="allow")

    role: str | None = None
    content: str | list[dict[str, object]] | None = None


class AnswersChoice(BaseModel):
    """A single completion choice returned by the answers API."""

    model_config = ConfigDict(extra="allow")

    index: int | None = None
    message: AnswersOutputMessage | None = None
    delta: AnswersDelta | None = None
    finish_reason: str | None = None


class AnswersCompletionTokensDetails(BaseModel):
    """Breakdown of completion tokens returned by the answers API."""

    model_config = ConfigDict(extra="allow")

    reasoning_tokens: int | None = None


class AnswersUsage(BaseModel):
    """Token usage metadata returned by the answers API."""

    model_config = ConfigDict(extra="allow")

    prompt_tokens: int | None = None
    completion_tokens: int | None = None
    total_tokens: int | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    completion_tokens_details: AnswersCompletionTokensDetails | None = None


class AnswersApiResponse(BaseModel):
    """Typed response returned by `/chat/completions`."""

    model_config = ConfigDict(extra="allow")

    id: str | None = None
    object: str | None = None
    created: int | None = None
    model: Literal["brave", "brave-pro"] | None = None
    system_fingerprint: str | None = None
    choices: list[AnswersChoice] = Field(default_factory=list)
    usage: AnswersUsage | None = None


class AnswersStreamingEvent(BaseModel):
    """A single parsed line from the answers streaming endpoint."""

    raw: str
    event: str | None = None
    text: str | None = None
    done: bool = False
    chunk: AnswersApiResponse | None = None
