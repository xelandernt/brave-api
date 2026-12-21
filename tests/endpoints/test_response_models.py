import pytest
from pydantic import ValidationError

from brave_api.image_search.models import ImageSearchApiResponse
from brave_api.llm_context.models import LLMContextApiResponse, LLMContextQueryParams
from brave_api.local_search.models import (
    LocalDescriptionsSearchApiResponse,
    LocalPoiSearchApiResponse,
    PlaceSearchApiResponse,
    PlaceSearchQueryParams,
)
from brave_api.news_search.models import NewsSearchApiResponse, NewsSearchQueryParams
from brave_api.spellcheck.models import SpellcheckApiResponse, SpellcheckQueryParams
from brave_api.suggest.models import SuggestSearchApiResponse, SuggestSearchQueryParams
from brave_api.video_search.models import VideoSearchApiResponse, VideoSearchQueryParams
from brave_api.web_search.models import (
    LocationResult,
    Product,
    Rating,
    SearchResult,
    WebSearchApiResponse,
    WebSearchQueryParams,
)


def test_web_search_results_keep_title_url_and_description() -> None:
    response = WebSearchApiResponse.model_validate(
        {
            "type": "search",
            "web": {
                "type": "search",
                "results": [
                    {
                        "type": "search_result",
                        "title": "Brave Search",
                        "url": "https://search.brave.com",
                        "description": "Private search",
                        "page_age": "2026-01-01T00:00:00",
                        "profile": {"name": "Brave", "url": "https://brave.com"},
                        "meta_url": {"hostname": "search.brave.com"},
                    }
                ],
            },
        }
    )

    assert response.web is not None
    assert response.web.family_friendly is True
    result = response.web.results[0]
    assert result.title == "Brave Search"
    assert result.url == "https://search.brave.com"
    assert result.description == "Private search"
    assert result.page_age == "2026-01-01T00:00:00"
    assert result.profile is not None
    assert result.profile.name == "Brave"
    assert result.meta_url is not None
    assert result.meta_url.favicon is None


def test_web_search_discussions_are_full_search_results() -> None:
    response = WebSearchApiResponse.model_validate(
        {
            "type": "search",
            "discussions": {
                "type": "search",
                "results": [
                    {
                        "type": "discussion",
                        "title": "Which browser?",
                        "url": "https://forum.example.com/t/1",
                        "data": {"forum_name": "Example forum", "num_answers": 3},
                    }
                ],
            },
        }
    )

    assert response.discussions is not None
    discussion = response.discussions.results[0]
    assert discussion.title == "Which browser?"
    assert discussion.url == "https://forum.example.com/t/1"
    assert discussion.data is not None
    assert discussion.data.forum_name == "Example forum"


def test_search_result_nested_shapes_match_api_field_names() -> None:
    result = SearchResult.model_validate(
        {
            "title": "A result",
            "url": "https://example.com",
            "faq": {
                "items": [
                    {
                        "question": "Q?",
                        "answer": "A.",
                        "title": "FAQ",
                        "url": "https://example.com/faq",
                    }
                ]
            },
            "book": {
                "title": "A book",
                "author": [{"name": "An author"}],
                "price": {"price": "9.99", "priceCurrency": "USD"},
            },
            "software": {
                "name": "tool",
                "datePublished": "2026-01-01",
                "programmingLanguage": "Python",
            },
            "product": {
                "type": "Product",
                "name": "Widget",
                "price": "1.00",
                "thumbnail": {"src": "https://example.com/t.png"},
            },
        }
    )

    assert result.is_source_local is False
    assert result.faq is not None
    assert result.faq.items[0].question == "Q?"
    assert result.book is not None
    assert result.book.author[0].type == "person"
    assert result.book.price is not None
    assert result.book.price.priceCurrency == "USD"
    assert result.software is not None
    assert result.software.datePublished == "2026-01-01"
    assert result.software.programmingLanguage == "Python"
    assert result.product is not None
    assert result.product.type == "Product"


def test_location_result_accepts_documented_and_legacy_shapes() -> None:
    web_result = {
        "title": "Review",
        "url": "https://example.com/review",
        "meta_url": {"hostname": "example.com"},
    }
    base = {
        "title": "Cafe",
        "url": "https://example.com/cafe",
        "provider_url": "https://example.com",
    }

    documented = LocationResult.model_validate(
        {**base, "timezone_offset": -28800, "results": [web_result]}
    )
    legacy = LocationResult.model_validate(
        {**base, "zoom_level": 12, "timezone_offset": "-08:00", "results": web_result}
    )

    assert documented.zoom_level == 7
    assert documented.timezone_offset == -28800
    assert isinstance(documented.results, list)
    assert legacy.zoom_level == 12
    assert legacy.timezone_offset == "-08:00"


def test_rating_is_not_tripadvisor_unless_the_api_says_so() -> None:
    assert Rating(ratingValue=4.5, bestRating=5).is_tripadvisor is False


def test_infobox_allows_null_attribute_values_and_missing_location_fields() -> None:
    response = WebSearchApiResponse.model_validate(
        {
            "type": "search",
            "infobox": {
                "type": "graph",
                "results": [
                    {
                        "type": "infobox",
                        "subtype": "location",
                        "title": "San Francisco",
                        "url": "https://example.com/sf",
                        "position": 1,
                        "attributes": [["Population", None]],
                    }
                ],
            },
        }
    )

    assert response.infobox is not None
    assert response.infobox.results[0].attributes == [["Population", None]]


def test_image_search_tolerates_null_result_fields() -> None:
    response = ImageSearchApiResponse.model_validate(
        {
            "type": "images",
            "query": {"original": "cat", "spellcheck_off": None},
            "results": [
                {
                    "type": "image_result",
                    "title": None,
                    "url": "https://example.com/cat",
                    "source": None,
                    "page_fetched": None,
                    "thumbnail": {"src": None},
                    "properties": None,
                    "meta_url": {"scheme": "https", "favicon": None},
                }
            ],
        }
    )

    assert response.results[0].url == "https://example.com/cat"
    assert response.results[0].title is None


def test_list_endpoints_default_to_empty_results() -> None:
    query = {"original": "nothing"}

    assert (
        NewsSearchApiResponse.model_validate({"type": "news", "query": query}).results
        == []
    )
    assert (
        VideoSearchApiResponse.model_validate(
            {"type": "videos", "query": query}
        ).results
        == []
    )
    assert (
        SuggestSearchApiResponse.model_validate(
            {"type": "suggest", "query": query}
        ).results
        == []
    )
    assert (
        SpellcheckApiResponse.model_validate(
            {"type": "spellcheck", "query": query}
        ).results
        == []
    )


def test_video_search_allows_results_without_video_data() -> None:
    response = VideoSearchApiResponse.model_validate(
        {
            "type": "videos",
            "query": {"original": "python"},
            "results": [
                {
                    "type": "video_result",
                    "title": "Python",
                    "url": "https://example.com/v",
                    "video": None,
                    "meta_url": {"netloc": None},
                }
            ],
        }
    )

    assert response.results[0].video is None


def test_local_lookups_allow_unknown_ids_as_null_entries() -> None:
    pois = LocalPoiSearchApiResponse.model_validate(
        {"type": "local_pois", "results": [None]}
    )
    descriptions = LocalDescriptionsSearchApiResponse.model_validate(
        {"type": "local_descriptions", "results": [None, {"id": "loc-1"}]}
    )

    assert pois.results == [None]
    assert descriptions.results is not None
    assert descriptions.results[0] is None


def test_llm_context_response_defaults_when_nothing_is_grounded() -> None:
    response = LLMContextApiResponse.model_validate({})

    assert response.grounding.generic == []
    assert response.sources == {}


def test_web_and_llm_context_queries_allow_600_chars_and_75_words() -> None:
    long_query = ("word " * 75).strip()
    assert WebSearchQueryParams(q=long_query).q == long_query
    assert LLMContextQueryParams(q="x" * 600).q

    with pytest.raises(ValidationError):
        WebSearchQueryParams(q="word " * 76)
    with pytest.raises(ValidationError):
        WebSearchQueryParams(q="x" * 601)


@pytest.mark.parametrize(
    "params",
    [
        WebSearchQueryParams,
        LLMContextQueryParams,
        SuggestSearchQueryParams,
        SpellcheckQueryParams,
    ],
)
def test_country_accepts_all_for_worldwide(
    params: type[WebSearchQueryParams]
    | type[LLMContextQueryParams]
    | type[SuggestSearchQueryParams]
    | type[SpellcheckQueryParams],
) -> None:
    assert params(q="python", country="ALL").country == "ALL"
    assert params(q="python", country="DE").country == "DE"

    with pytest.raises(ValidationError):
        params(q="python", country="USA")


def test_place_search_accepts_documented_count_and_radius_bounds() -> None:
    params = PlaceSearchQueryParams(
        q="coffee",
        latitude=37.7749,
        longitude=-122.4194,
        radius=0.5,
        count=100,
        country="ALL",
    )

    assert params.radius == 0.5
    assert params.count == 100

    with pytest.raises(ValidationError):
        PlaceSearchQueryParams.model_validate(
            {"location": "san francisco", "count": 101}  # type: ignore[arg-type]
        )


def test_web_search_exposes_query_and_result_metadata() -> None:
    response = WebSearchApiResponse.model_validate(
        {
            "type": "search",
            "query": {
                "original": "site:example.com python",
                "cleaned": "python",
                "related_queries": ["python tutorial"],
                "search_operators": {"applied": True, "sites": ["example.com"]},
            },
            "web": {
                "type": "search",
                "results": [
                    {
                        "title": "Python",
                        "url": "https://example.com/python",
                        "fetched_content_timestamp": 1766275200,
                        "search_operators_fallback": False,
                        "thumbnail": {
                            "src": "https://example.com/t.png",
                            "logo": True,
                            "width": 64,
                            "height": 64,
                        },
                        "icons": [{"href": "https://example.com/favicon.ico"}],
                        "article": {
                            "author": [{"name": "A. Writer"}],
                            "publisher": {"name": "Example News"},
                        },
                        "product": {
                            "type": "Product",
                            "name": "Widget",
                            "price": "1.00",
                            "url": "https://example.com/widget",
                            "gtin13": "0000000000000",
                            "thumbnail": {"src": "https://example.com/w.png"},
                        },
                    }
                ],
            },
        }
    )

    assert response.query is not None
    assert response.query.cleaned == "python"
    assert response.query.related_queries == ["python tutorial"]
    assert response.query.search_operators is not None
    assert response.query.search_operators.sites == ["example.com"]
    assert response.web is not None
    result = response.web.results[0]
    assert result.fetched_content_timestamp == 1766275200
    assert result.search_operators_fallback is False
    assert result.thumbnail is not None
    assert result.thumbnail.logo is True
    assert result.icons is not None
    assert result.icons[0].href == "https://example.com/favicon.ico"
    assert result.article is not None
    assert result.article.author is not None
    assert result.article.author[0].name == "A. Writer"
    assert result.article.publisher is not None
    assert result.article.publisher.name == "Example News"
    assert isinstance(result.product, Product)
    assert result.product.gtin13 == "0000000000000"


def test_vertical_searches_expose_extra_and_result_metadata() -> None:
    images = ImageSearchApiResponse.model_validate(
        {
            "type": "images",
            "query": {"original": "cat"},
            "results": [
                {
                    "url": "https://example.com/cat",
                    "confidence": "high",
                    "thumbnail": {"src": "https://example.com/c.png", "width": 500},
                }
            ],
            "extra": {"might_be_offensive": True},
        }
    )
    videos = VideoSearchApiResponse.model_validate(
        {
            "type": "videos",
            "query": {"original": "cat", "cleaned": "cat"},
            "results": [],
            "extra": {"might_be_offensive": False},
        }
    )
    news = NewsSearchApiResponse.model_validate(
        {
            "type": "news",
            "query": {"original": "cat"},
            "results": [
                {
                    "type": "news_result",
                    "title": "Cat news",
                    "url": "https://example.com/news",
                    "icons": [{"href": "https://example.com/favicon.ico"}],
                }
            ],
        }
    )

    assert images.extra is not None
    assert images.extra.might_be_offensive is True
    assert images.results[0].confidence == "high"
    assert images.results[0].thumbnail is not None
    assert images.results[0].thumbnail.width == 500
    assert videos.extra is not None
    assert videos.query.cleaned == "cat"
    assert news.results[0].type == "news_result"
    assert news.results[0].icons is not None


def test_place_search_types_area_and_address_matches() -> None:
    response = PlaceSearchApiResponse.model_validate(
        {
            "type": "locations",
            "location": {
                "name": "San Francisco",
                "country": "US",
                "coordinates": [37.77, -122.41],
            },
            "cities": [
                {
                    "type": "city",
                    "name": "San Francisco",
                    "country": "US",
                    "coordinates": [37.77, -122.41],
                    "thumbnail": {"src": "https://example.com/sf.png"},
                }
            ],
            "addresses": [
                {
                    "type": "address",
                    "name": "1 Market St",
                    "coordinates": [37.79, -122.39],
                    "zoom_level": 15,
                }
            ],
            "mixed": [{"type": "cities", "index": 0}],
        }
    )

    assert response.location is not None
    assert response.location.coordinates == [37.77, -122.41]
    assert response.cities is not None
    assert response.cities[0].name == "San Francisco"
    assert response.addresses is not None
    assert response.addresses[0].zoom_level == 15
    assert response.mixed is not None
    assert response.mixed[0].all is False


def test_llm_context_sources_expose_source_metadata() -> None:
    response = LLMContextApiResponse.model_validate(
        {
            "grounding": {"generic": []},
            "sources": {
                "https://example.com": {
                    "title": "Example",
                    "hostname": "example.com",
                    "site_name": "Example",
                    "favicon": "https://example.com/favicon.ico",
                    "thumbnail": {"src": "https://example.com/t.png"},
                    "robotstxt_status": "allow",
                    "fetched_content_timestamp": 1766275200,
                }
            },
        }
    )

    source = response.sources["https://example.com"]
    assert source.site_name == "Example"
    assert source.thumbnail is not None
    assert source.fetched_content_timestamp == 1766275200


def test_new_request_parameters_are_only_sent_when_set() -> None:
    assert WebSearchQueryParams(q="python").model_dump(exclude_unset=True) == {
        "q": "python"
    }
    assert WebSearchQueryParams(
        q="python", include_fetch_metadata=True, operators_fallback=True
    ).model_dump(exclude_unset=True) == {
        "q": "python",
        "include_fetch_metadata": True,
        "operators_fallback": True,
    }
    assert NewsSearchQueryParams(q="python", extra_snippets=True).extra_snippets
    assert VideoSearchQueryParams(q="python", operators_fallback=False).model_dump(
        exclude_unset=True
    ) == {"q": "python", "operators_fallback": False}

    llm = LLMContextQueryParams(
        q="python",
        enable_source_metadata=True,
        safesearch="strict",
        spellcheck=False,
        operators=False,
    )
    assert llm.model_dump(exclude_unset=True) == {
        "q": "python",
        "enable_source_metadata": True,
        "safesearch": "strict",
        "spellcheck": False,
        "operators": False,
    }
    with pytest.raises(ValidationError):
        LLMContextQueryParams.model_validate({"q": "python", "safesearch": "lax"})
