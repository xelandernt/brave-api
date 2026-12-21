from typing import Literal, Optional, Union

from pydantic import BaseModel, Field, field_validator

from brave_api.util import (
    validate_country_code,
    validate_freshness,
    validate_query_word_limit,
    validate_result_filter,
)


class Thumbnail(BaseModel):
    src: str
    original: str | None = None
    alt: str | None = None
    height: int | None = None
    width: int | None = None
    bg_color: str | None = None
    logo: bool | None = None
    duplicated: bool | None = None
    theme: str | None = None


class Icon(BaseModel):
    href: str
    sizes: str | None = None
    rel: str | None = None
    type: str | None = None
    ext: str | None = None


class Profile(BaseModel):
    name: str
    long_name: str | None = None
    url: str | None = None
    img: str | None = None


class Rating(BaseModel):
    ratingValue: float
    bestRating: float
    reviewCount: int | None = None
    profile: Profile | None = None
    is_tripadvisor: bool = False


class Thing(BaseModel):
    type: str
    name: str | None = None
    url: str | None = None
    thumbnail: Thumbnail | None = None


class Person(BaseModel):
    type: str = "person"
    name: str | None = None
    url: str | None = None
    thumbnail: Thumbnail | None = None
    email: str | None = None


class MetaUrl(BaseModel):
    scheme: str | None = None
    netloc: str | None = None
    hostname: str | None = None
    favicon: str | None = None
    path: str | None = None


class Contact(BaseModel):
    email: str | None = None
    telephone: str | None = None


class ContactPoint(Thing):
    type: str = "contact_point"
    telephone: str | None = None
    email: str | None = None


class DataProvider(BaseModel):
    type: Literal["external"] = "external"
    name: str
    url: str
    long_name: str | None = None
    img: str | None = None


class Unit(BaseModel):
    value: float
    units: str


class Answer(BaseModel):
    text: str
    author: str | None = None
    upvoteCount: int | None = None
    downvoteCount: int | None = None


class QAPage(BaseModel):
    question: str
    answer: Answer


class QA(BaseModel):
    question: str
    answer: str
    title: str
    url: str
    meta_url: MetaUrl | None = None


class FAQ(BaseModel):
    type: Literal["faq"] = "faq"
    results: list[QA]


class ResultFAQ(BaseModel):
    """Frequently asked questions attached to a single search result."""

    items: list[QA]


class ForumData(BaseModel):
    forum_name: str
    num_answers: int | None = None
    score: str | None = None
    title: str | None = None
    question: str | None = None
    top_comment: str | None = None


class Result(BaseModel):
    title: str
    url: str
    is_source_local: bool = False
    is_source_both: bool = False
    description: str | None = None
    page_age: str | None = None
    page_fetched: str | None = None
    fetched_content_timestamp: int | None = None
    profile: Profile | None = None
    language: str | None = None
    family_friendly: bool = True


class _SearchResultBase(Result):
    subtype: str = "generic"
    is_live: bool = False
    deep_results: Optional["DeepResult"] = None
    schemas: list[object] | None = None
    meta_url: MetaUrl | None = None
    thumbnail: Thumbnail | None = None
    age: str | None = None
    location: Optional["LocationResult"] = None
    restaurant: Optional["LocationResult"] = Field(
        None, description="Deprecated by Brave in favor of `location`."
    )
    video: Optional["VideoData"] = None
    movie: Optional["MovieData"] = None
    faq: ResultFAQ | None = None
    qa: QAPage | None = None
    book: Optional["Book"] = None
    rating: Rating | None = None
    article: Optional["Article"] = None
    product: Union["Product", "Review"] | None = None
    product_cluster: list[Union["Product", "Review"]] | None = None
    cluster_type: str | None = None
    cluster: list[Result] | None = None
    creative_work: Optional["CreativeWork"] = None
    music_recording: Optional["MusicRecording"] = None
    review: Optional["Review"] = None
    software: Optional["Software"] = None
    recipe: Optional["Recipe"] = None
    organization: Optional["Organization"] = None
    content_type: str | None = None
    extra_snippets: list[str] | None = None
    icons: list[Icon] | None = None
    search_operators_fallback: bool | None = None


class SearchResult(_SearchResultBase):
    type: Literal["search_result"] = "search_result"


class DiscussionResult(_SearchResultBase):
    type: Literal["discussion"] = "discussion"
    data: ForumData | None = None


class Discussions(BaseModel):
    type: Literal["search"] = "search"
    results: list[DiscussionResult]
    mutated_by_goggles: bool = False


class LocationWebResult(Result):
    meta_url: MetaUrl


class LocationResult(Result):
    type: Literal["location_result"] = "location_result"
    id: str | None = None
    provider_url: str
    coordinates: list[float] | None = None
    zoom_level: int = 7
    thumbnail: Thumbnail | None = None
    postal_address: Optional["PostalAddress"] = None
    opening_hours: Optional["OpeningHours"] = None
    contact: Contact | None = None
    price_range: str | None = None
    rating: Rating | None = None
    distance: Unit | None = None
    profiles: list[DataProvider] | None = None
    reviews: Optional["Reviews"] = None
    pictures: Optional["PictureResults"] = None
    action: Optional["Action"] = None
    serves_cuisine: list[str] | None = None
    categories: list[str] | None = None
    icon_category: str | None = None
    results: list[LocationWebResult] | LocationWebResult | None = None
    timezone: str | None = None
    timezone_offset: int | str | None = None


class Locations(BaseModel):
    type: Literal["locations"] = "locations"
    results: list[LocationResult]
    provider: dict[str, object] | None = None


class Summarizer(BaseModel):
    type: Literal["summarizer"] = "summarizer"
    key: str


class RichCallbackHint(BaseModel):
    vertical: str
    callback_key: str


class RichCallbackInfo(BaseModel):
    type: Literal["rich"] = "rich"
    hint: RichCallbackHint | None = None


class ResultReference(BaseModel):
    type: str
    index: int | None = None
    all: bool = False


class MixedResponse(BaseModel):
    type: Literal["mixed"] = "mixed"
    main: list[ResultReference] | None = None
    top: list[ResultReference] | None = None
    side: list[ResultReference] | None = None


class WebSearchApiResponse(BaseModel):
    type: Literal["search"]
    discussions: Discussions | None = None
    faq: FAQ | None = None
    infobox: Optional["GraphInfobox"] = None
    locations: Locations | None = None
    mixed: MixedResponse | None = None
    news: Optional["News"] = None
    query: Optional["Query"] = None
    videos: Optional["Videos"] = None
    web: Optional["Search"] = None
    summarizer: Summarizer | None = None
    rich: RichCallbackInfo | None = None


class Search(BaseModel):
    type: Literal["search"] = "search"
    results: list[SearchResult]
    family_friendly: bool = True


class SearchOperators(BaseModel):
    applied: bool = False
    cleaned_query: str | None = None
    sites: list[str] | None = None


class Query(BaseModel):
    original: str
    show_strict_warning: bool | None = None
    altered: str | None = None
    cleaned: str | None = None
    safesearch: bool | None = None
    is_navigational: bool | None = None
    is_geolocal: bool | None = None
    local_decision: str | None = None
    local_locations_idx: int | None = None
    is_trending: bool | None = None
    is_news_breaking: bool | None = None
    ask_for_location: bool | None = None
    language: Optional["Language"] = None
    spellcheck_off: bool | None = None
    country: str | None = None
    bad_results: bool | None = None
    should_fallback: bool | None = None
    lat: str | None = None
    long: str | None = None
    postal_code: str | None = None
    city: str | None = None
    state: str | None = None
    header_country: str | None = None
    more_results_available: bool | None = None
    custom_location_label: str | None = None
    reddit_cluster: str | None = None
    search_operators: SearchOperators | None = None
    related_queries: list[str] | None = None


class Language(BaseModel):
    main: str


class NewsResult(Result):
    type: str | None = None
    meta_url: MetaUrl | None = None
    source: str | None = None
    breaking: bool | None = None
    is_live: bool | None = None
    thumbnail: Thumbnail | None = None
    age: str | None = None
    extra_snippets: list[str] | None = None
    icons: list[Icon] | None = None
    search_operators_fallback: bool | None = None


class News(BaseModel):
    type: Literal["news"] = "news"
    results: list[NewsResult]
    mutated_by_goggles: bool = False


class VideoData(BaseModel):
    duration: str | None = None
    views: int | str | None = None
    creator: str | None = None
    publisher: str | None = None
    thumbnail: Thumbnail | None = None
    tags: list[str] | None = None
    author: Profile | None = None
    requires_subscription: bool | None = None


class VideoResult(Result):
    type: Literal["video_result"] = "video_result"
    video: VideoData | None = None
    meta_url: MetaUrl | None = None
    thumbnail: Thumbnail | None = None
    age: str | None = None
    publisher: str | None = None
    search_operators_fallback: bool | None = None


class Videos(BaseModel):
    type: Literal["videos"] = "videos"
    results: list[VideoResult]
    mutated_by_goggles: bool | None = False


class DeepResult(BaseModel):
    news: list[NewsResult] | None = None
    buttons: list["ButtonResult"] | None = None
    videos: list[VideoResult] | None = None
    images: list["Image"] | None = None


class ButtonResult(BaseModel):
    type: Literal["button_result"] = "button_result"
    title: str
    url: str


class ImageProperties(BaseModel):
    url: str
    resized: str
    placeholder: str
    height: int | None = None
    width: int | None = None
    format: str | None = None
    content_size: str | None = None


class Image(BaseModel):
    thumbnail: Thumbnail
    url: str | None = None
    properties: ImageProperties | None = None


class Review(BaseModel):
    type: Literal["Review", "review"] = "Review"
    name: str
    thumbnail: Thumbnail
    description: str
    rating: Rating


class Product(BaseModel):
    type: Literal["Product", "product"] = "Product"
    name: str
    url: str | None = None
    category: str | None = None
    price: str
    thumbnail: Thumbnail
    description: str | None = None
    offers: list["Offer"] | None = None
    rating: Rating | None = None
    gtin: str | None = None
    gtin8: str | None = None
    gtin12: str | None = None
    gtin13: str | None = None
    gtin14: str | None = None


class Offer(BaseModel):
    url: str
    priceCurrency: str
    price: str


class Book(BaseModel):
    title: str
    author: list[Person]
    date: str | None = None
    price: Optional["Price"] = None
    pages: int | None = None
    publisher: Person | None = None
    rating: Rating | None = None


class Price(BaseModel):
    price: str
    priceCurrency: str


class Article(BaseModel):
    author: list[Person] | None = None
    date: str | None = None
    publisher: Optional["Organization"] = None
    thumbnail: Thumbnail | None = None
    isAccessibleForFree: bool | None = None


class Organization(BaseModel):
    type: str = "organization"
    name: str | None = None
    url: str | None = None
    thumbnail: Thumbnail | None = None
    contact_points: list[ContactPoint] | None = None


class Software(BaseModel):
    name: str | None = None
    author: str | None = None
    version: str | None = None
    codeRepository: str | None = None
    homepage: str | None = None
    datePublished: str | None = None
    is_npm: bool | None = None
    is_pypi: bool | None = None
    stars: int | None = None
    forks: int | None = None
    programmingLanguage: str | None = None


class MusicRecording(BaseModel):
    name: str
    thumbnail: Thumbnail | None = None
    rating: Rating | None = None


class MovieData(BaseModel):
    name: str | None = None
    description: str | None = None
    url: str | None = None
    thumbnail: Thumbnail | None = None
    release: str | None = None
    directors: list[Person] | None = None
    actors: list[Person] | None = None
    rating: Rating | None = None
    duration: str | None = None
    genre: list[str] | None = None
    query: str | None = None


class PostalAddress(BaseModel):
    type: Literal["PostalAddress"] = "PostalAddress"
    country: str | None = None
    postalCode: str | None = None
    streetAddress: str | None = None
    addressRegion: str | None = None
    addressLocality: str | None = None
    displayAddress: str


class DayOpeningHours(BaseModel):
    abbr_name: str
    full_name: str
    opens: str
    closes: str


class OpeningHours(BaseModel):
    current_day: list[DayOpeningHours] | None = None
    days: list[list[DayOpeningHours]] | None = None


class Reviews(BaseModel):
    results: list["TripAdvisorReview"]  # TripAdvisorReview
    viewMoreUrl: str
    reviews_in_foreign_language: bool


class TripAdvisorReview(BaseModel):
    title: str
    description: str
    date: str
    rating: Rating
    author: Person
    review_url: str
    language: str


class Action(BaseModel):
    type: str
    url: str


# Infobox / Graph section


class AbstractGraphInfobox(Result):
    type: str = "infobox"
    position: int
    label: str | None = None
    category: str | None = None
    long_desc: str | None = None
    thumbnail: Thumbnail | None = None
    attributes: list[list[str | None]] | None = None
    profiles: list[Profile] | list[DataProvider] | None = None
    website_url: str | None = None
    ratings: list[Rating] | None = None
    providers: list[DataProvider] | None = None
    distance: Unit | None = None
    images: list[Thumbnail] | None = None
    movie: MovieData | None = None


class GenericInfobox(AbstractGraphInfobox):
    subtype: str = "generic"
    found_in_urls: list[str] | None = None


class EntityInfobox(AbstractGraphInfobox):
    subtype: Literal["entity"] = "entity"


class QAInfobox(AbstractGraphInfobox):
    subtype: Literal["code"] = "code"
    data: QAPage
    meta_url: MetaUrl | None = None


class InfoboxWithLocation(AbstractGraphInfobox):
    subtype: Literal["location"] = "location"
    found_in_urls: list[str] | None = None
    is_location: bool = False
    coordinates: list[float] | None = None
    zoom_level: int | None = None
    location: LocationResult | None = None


class InfoboxPlace(AbstractGraphInfobox):
    subtype: Literal["place"] = "place"
    found_in_urls: list[str] | None = None
    is_location: bool = False
    coordinates: list[float] | None = None
    zoom_level: int | None = None
    location: LocationResult


class GraphInfobox(BaseModel):
    type: Literal["graph"] = "graph"
    results: list[
        GenericInfobox | QAInfobox | InfoboxPlace | InfoboxWithLocation | EntityInfobox
    ]


class PictureResults(BaseModel):
    viewMoreUrl: str | None = None
    results: list[Thumbnail]


class Recipe(BaseModel):
    title: str
    description: str
    thumbnail: Thumbnail
    url: str
    domain: str
    favicon: str
    time: str | None = None
    prep_time: str | None = None
    cook_time: str | None = None
    ingredients: str | None = None
    instructions: list["HowTo"] | None = None
    servings: int | None = None
    calories: int | None = None
    publisher: str | None = None
    rating: Rating | None = None
    recipeCategory: str | None = None
    recipeCuisine: str | None = None
    video: VideoData | None = None


class HowTo(BaseModel):
    text: str
    name: str | None = None
    url: str | None = None
    image: list[str] | None = None


class CreativeWork(BaseModel):
    name: str
    thumbnail: Thumbnail
    rating: Rating | None = None


# Resolve forward references for all relevant models
SearchResult.model_rebuild()
DiscussionResult.model_rebuild()
DeepResult.model_rebuild()
LocationResult.model_rebuild()
Product.model_rebuild()
Book.model_rebuild()
Article.model_rebuild()
Reviews.model_rebuild()
TripAdvisorReview.model_rebuild()
Query.model_rebuild()
WebSearchApiResponse.model_rebuild()
Recipe.model_rebuild()
HowTo.model_rebuild()
CreativeWork.model_rebuild()


class WebSearchQueryParams(BaseModel):
    q: str = Field(
        ...,
        min_length=1,
        max_length=600,
        description="The user’s search query term. Can not be empty. Max 600 chars and 75 words.",
    )
    country: str | None = Field(
        "US",
        description="2 character country code, or ALL for worldwide results.",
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
    count: int | None = Field(
        20, ge=1, le=20, description="Number of search results to return (max 20)."
    )
    offset: int | None = Field(
        0, ge=0, le=9, description="Zero-based page offset (max 9)."
    )
    safesearch: str | None = Field(
        "moderate",
        pattern="^(off|moderate|strict)$",
        description="Adult content filter: off, moderate, strict.",
    )
    freshness: str | None = Field(
        None,
        description=(
            "Limits discovery to a time window. One of: pd (24h), pw (7d), pm (31d), py (365d), "
            "or range YYYY-MM-DDtoYYYY-MM-DD."
        ),
    )
    text_decorations: bool | None = Field(
        True,
        description="Whether display strings include decoration markers (highlighting).",
    )
    spellcheck: bool | None = Field(True, description="Spellcheck provided query.")
    result_filter: str | None = Field(
        None,
        description=(
            "Comma delimited result types to include. E.g. discussions,faq,news,web,infobox,query,summarizer,videos,locations."
        ),
    )
    goggles_id: str | None = Field(
        None,
        description="(Deprecated) Goggle for custom re-ranking (use `goggles` instead).",
    )
    goggles: list[str] | None = Field(
        None, description="List of goggle URLs/definitions for custom re-ranking."
    )
    units: str | None = Field(
        None,
        pattern="^(metric|imperial)$",
        description="Measurement units: metric, imperial.",
    )
    extra_snippets: bool | None = Field(
        None, description="Get up to 5 additional, alternative result snippets."
    )
    summary: bool | None = Field(
        None, description="Enable summary key generation in web search results."
    )
    include_fetch_metadata: bool | None = Field(
        None,
        description="Include `fetched_content_timestamp` in each result.",
    )
    operators_fallback: bool | None = Field(
        None,
        description=(
            "Try relaxed search operator matching first, falling back to the "
            "original results if nothing matches."
        ),
    )
    enable_rich_callback: bool | None = Field(
        False,
        description="Enable rich callback support for real-time rich results.",
    )
    operators: bool | None = Field(
        True, description="Whether to apply search operators."
    )

    @field_validator("q")
    @classmethod
    def validate_q_word_limit(cls, v: str) -> str:
        return validate_query_word_limit(v, limit=75)

    @field_validator("country")
    @classmethod
    def validate_country(cls, v: str | None) -> str | None:
        return validate_country_code(v)

    @field_validator("freshness")
    @classmethod
    def validate_freshness(cls, v: str | None) -> str | None:
        return validate_freshness(v)

    @field_validator("result_filter")
    @classmethod
    def validate_result_filter(cls, v: str | None) -> str | None:
        return validate_result_filter(v)


_LOCAL_EXPORTS = {
    "LocalDescriptionsQueryParams",
    "LocalDescriptionsSearchApiResponse",
    "LocalPoiSearchApiResponse",
    "LocalSearchQueryParams",
    "LocationDescription",
    "PlaceSearchApiResponse",
    "PlaceSearchQueryParams",
    "ResolvedLocation",
}


def __getattr__(name: str) -> object:
    if name in _LOCAL_EXPORTS:
        from brave_api.local_search import models as local_models

        return getattr(local_models, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
