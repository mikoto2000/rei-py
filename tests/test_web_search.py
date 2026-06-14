from __future__ import annotations

import unittest

from rei.web_search import (
    BraveSearchProvider,
    DuckDuckGoHtmlProvider,
    ProviderProperties,
    WebPageFetcher,
    WebPageExtractor,
    WebSearchAggregator,
    WebSearchContext,
    WebSearchOrchestrator,
    WebSearchPage,
    WebSearchProperties,
    WebSearchQueryPlanner,
    WebSearchResult,
    WebSearchService,
    WebSearchTools,
)


class WebSearchModelTest(unittest.TestCase):
    def test_web_search_result_holds_java_fields(self):
        result = WebSearchResult(
            title="Spring AI",
            url="https://example.com/spring-ai",
            snippet="Spring AI official documentation",
            published_at="2026-04-01",
        )

        self.assertEqual("Spring AI", result.title)
        self.assertEqual("https://example.com/spring-ai", result.url)
        self.assertEqual("Spring AI official documentation", result.snippet)
        self.assertEqual("2026-04-01", result.published_at)

    def test_web_search_properties_default_to_disabled_duckduckgo(self):
        properties = WebSearchProperties()

        self.assertFalse(properties.enabled)
        self.assertEqual(10, properties.timeout_seconds)
        self.assertEqual(5, properties.max_results)
        self.assertEqual(
            [ProviderProperties(name="duckduckgo", base_url="https://html.duckduckgo.com/html/", api_key="")],
            properties.providers,
        )

    def test_provider_properties_default_api_key_to_blank(self):
        provider = ProviderProperties(name="brave", base_url="https://api.search.brave.com/res/v1/web/search")

        self.assertEqual("", provider.api_key)


class FakeWebSearchHttpResponse:
    def __init__(self, status_code: int, text: str):
        self.status_code = status_code
        self.text = text


class FakeWebSearchHttpClient:
    def __init__(self, response):
        self.response = response
        self.requests = []

    def get(self, url, *, timeout, headers):
        self.requests.append((url, timeout, headers))
        return self.response


class DuckDuckGoHtmlProviderTest(unittest.TestCase):
    def test_search_calls_endpoint_and_parses_results(self):
        http_client = FakeWebSearchHttpClient(
            FakeWebSearchHttpResponse(
                200,
                """
                <html>
                  <div class="result">
                    <a class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fspring-ai">Spring AI</a>
                    <a class="result__snippet">Spring AI official documentation</a>
                  </div>
                  <div class="result">
                    <a class="result__a" href="https://example.com/duck">Duck result</a>
                    <span class="result__snippet">Duck snippet</span>
                  </div>
                </html>
                """,
            )
        )
        provider = DuckDuckGoHtmlProvider(http_client=http_client)

        results = provider.search(
            ProviderProperties("duckduckgo", "https://html.duckduckgo.com/html/"),
            "spring ai",
            2,
            timeout_seconds=10,
        )

        self.assertEqual("https://html.duckduckgo.com/html/?q=spring+ai", http_client.requests[0][0])
        self.assertEqual(10, http_client.requests[0][1])
        self.assertEqual({"Accept": "text/html", "User-Agent": "Rei/0.0.1"}, http_client.requests[0][2])
        self.assertEqual(
            [
                WebSearchResult("Spring AI", "https://example.com/spring-ai", "Spring AI official documentation", None),
                WebSearchResult("Duck result", "https://example.com/duck", "Duck snippet", None),
            ],
            results,
        )

    def test_parse_results_skips_entries_without_link_or_url(self):
        provider = DuckDuckGoHtmlProvider()

        results = provider.parse_results(
            """
            <div class="result"><span class="result__snippet">missing link</span></div>
            <div class="result"><a class="result__a" href="">missing url</a></div>
            <div class="result"><a class="result__a" href="https://example.com/ok">OK</a></div>
            """,
            3,
        )

        self.assertEqual([WebSearchResult("OK", "https://example.com/ok", "", None)], results)

    def test_parse_results_limits_count(self):
        provider = DuckDuckGoHtmlProvider()

        results = provider.parse_results(
            """
            <div class="result"><a class="result__a" href="https://example.com/1">One</a></div>
            <div class="result"><a class="result__a" href="https://example.com/2">Two</a></div>
            """,
            1,
        )

        self.assertEqual(["https://example.com/1"], [result.url for result in results])

    def test_search_raises_on_http_error(self):
        provider = DuckDuckGoHtmlProvider(http_client=FakeWebSearchHttpClient(FakeWebSearchHttpResponse(500, "error")))

        with self.assertRaisesRegex(RuntimeError, "Web search failed with status 500: error"):
            provider.search(ProviderProperties("duckduckgo", "https://html.duckduckgo.com/html/"), "spring ai", 2, 10)


class BraveSearchProviderTest(unittest.TestCase):
    def test_search_calls_brave_endpoint_and_parses_results(self):
        http_client = FakeWebSearchHttpClient(
            FakeWebSearchHttpResponse(
                200,
                """
                {
                  "web": {
                    "results": [
                      {
                        "title": "Spring AI",
                        "url": "https://example.com/spring-ai",
                        "description": "Spring AI official documentation",
                        "age": "2026-04-01"
                      },
                      {
                        "title": "Brave result",
                        "url": "https://example.com/brave",
                        "description": "Brave snippet"
                      }
                    ]
                  }
                }
                """,
            )
        )
        provider = BraveSearchProvider(http_client=http_client)

        results = provider.search(
            ProviderProperties("brave", "https://api.search.brave.com/res/v1/web/search", "test-key"),
            "spring ai",
            2,
            timeout_seconds=10,
        )

        self.assertEqual("https://api.search.brave.com/res/v1/web/search?q=spring+ai&count=2", http_client.requests[0][0])
        self.assertEqual(
            {"Accept": "application/json", "X-Subscription-Token": "test-key"},
            http_client.requests[0][2],
        )
        self.assertEqual(
            [
                WebSearchResult("Spring AI", "https://example.com/spring-ai", "Spring AI official documentation", "2026-04-01"),
                WebSearchResult("Brave result", "https://example.com/brave", "Brave snippet", None),
            ],
            results,
        )

    def test_search_requires_api_key(self):
        provider = BraveSearchProvider()

        with self.assertRaisesRegex(RuntimeError, "Web search API key is not configured for provider brave."):
            provider.search(ProviderProperties("brave", "https://api.search.brave.com/res/v1/web/search", ""), "spring ai", 2, 10)

    def test_parse_results_returns_empty_when_web_results_are_missing(self):
        provider = BraveSearchProvider()

        self.assertEqual([], provider.parse_results("{}", 3))

    def test_parse_results_limits_count(self):
        provider = BraveSearchProvider()

        results = provider.parse_results(
            """
            {"web":{"results":[
              {"title":"One","url":"https://example.com/1","description":"one"},
              {"title":"Two","url":"https://example.com/2","description":"two"}
            ]}}
            """,
            1,
        )

        self.assertEqual(["https://example.com/1"], [result.url for result in results])


class WebPageExtractorTest(unittest.TestCase):
    def test_extract_builds_readable_page_content_from_html(self):
        extractor = WebPageExtractor()
        result = WebSearchResult("Fallback title", "https://example.com/article", "Fallback snippet", None)

        page = extractor.extract(
            result,
            """
            <html>
              <head>
                <title>Spring AI Guide</title>
                <meta property="article:published_time" content="2026-04-01" />
              </head>
              <body>
                <nav>menu</nav>
                <article>
                  <h1>Spring AI Guide</h1>
                  <p>Spring AI supports tool calling.</p>
                  <p>It also supports vector stores.</p>
                </article>
                <script>console.log('ignore');</script>
              </body>
            </html>
            """,
        )

        self.assertEqual("Spring AI Guide", page.title)
        self.assertEqual("2026-04-01", page.published_at)
        self.assertIn("Spring AI supports tool calling.", page.content)
        self.assertIn("It also supports vector stores.", page.content)
        self.assertNotIn("menu", page.content)
        self.assertNotIn("ignore", page.content)

    def test_extract_falls_back_to_result_values(self):
        page = WebPageExtractor().extract(
            WebSearchResult("Fallback title", "https://example.com/article", "Fallback snippet", "2026-04-02"),
            "<html><body></body></html>",
        )

        self.assertEqual(WebSearchPage("Fallback title", "https://example.com/article", "Fallback snippet", "2026-04-02", "Fallback snippet"), page)


class WebPageFetcherTest(unittest.TestCase):
    def test_fetch_gets_page_and_extracts_content(self):
        http_client = FakeWebSearchHttpClient(
            FakeWebSearchHttpResponse(200, "<html><head><title>Fetched</title></head><body>Fetched body</body></html>")
        )
        fetcher = WebPageFetcher(WebSearchProperties(timeout_seconds=7), WebPageExtractor(), http_client=http_client)

        page = fetcher.fetch(WebSearchResult("Fallback", "https://example.com/page", "snippet", None))

        self.assertEqual("https://example.com/page", http_client.requests[0][0])
        self.assertEqual(7, http_client.requests[0][1])
        self.assertEqual({"Accept": "text/html,application/xhtml+xml"}, http_client.requests[0][2])
        self.assertEqual("Fetched", page.title)
        self.assertEqual("Fetched body", page.content)

    def test_fetch_raises_on_http_error(self):
        fetcher = WebPageFetcher(
            WebSearchProperties(timeout_seconds=7),
            WebPageExtractor(),
            http_client=FakeWebSearchHttpClient(FakeWebSearchHttpResponse(404, "not found")),
        )

        with self.assertRaisesRegex(RuntimeError, "Web page fetch failed with status 404: https://example.com/page"):
            fetcher.fetch(WebSearchResult("Fallback", "https://example.com/page", "snippet", None))


class WebSearchAggregatorTest(unittest.TestCase):
    def test_aggregate_promotes_official_and_detailed_pages_to_primary(self):
        aggregator = WebSearchAggregator()
        official = WebSearchPage(
            "Spring AI Docs",
            "https://docs.spring.io/spring-ai/reference/index.html",
            "Docs snippet",
            "2026-04-01",
            "Detailed official documentation content about Spring AI tool calling and vector stores.",
        )
        blog = WebSearchPage("Blog Post", "https://example.com/blog/spring-ai", "Blog snippet", None, "Short note")

        context = aggregator.aggregate([blog, official], 5)

        self.assertEqual(["https://docs.spring.io/spring-ai/reference/index.html"], [page.url for page in context.primary_results])
        self.assertEqual(["https://example.com/blog/spring-ai"], [page.url for page in context.secondary_results])

    def test_aggregate_keeps_top_ranked_pages_within_limit(self):
        pages = [
            WebSearchPage("Official", "https://docs.example.com/a", "s", "2026-04-01", "Detailed content one."),
            WebSearchPage("Developer", "https://developer.example.com/b", "s", "2026-04-02", "Detailed content two."),
            WebSearchPage("Blog", "https://example.com/c", "s", None, "Small"),
        ]

        context = WebSearchAggregator().aggregate(pages, 2)

        self.assertEqual(2, len(context.all_results()))
        self.assertNotIn("https://example.com/c", [page.url for page in context.all_results()])

    def test_web_search_context_primary_only(self):
        page = WebSearchPage("Docs", "https://docs.example.com", "s", None, "content")

        context = WebSearchContext.primary_only([page])

        self.assertEqual([page], context.primary_results)
        self.assertEqual([], context.secondary_results)
        self.assertEqual([page], context.all_results())


class WebSearchQueryPlannerTest(unittest.TestCase):
    def test_plan_returns_expanded_queries_without_duplicates(self):
        queries = WebSearchQueryPlanner().plan("Spring AI 使い方")

        self.assertEqual("Spring AI 使い方", queries[0])
        self.assertIn("Spring AI 使い方 official", queries)
        self.assertIn("Spring AI 使い方 latest", queries)
        self.assertEqual(len(queries), len(set(queries)))

    def test_plan_returns_empty_for_blank_query(self):
        self.assertEqual([], WebSearchQueryPlanner().plan("   "))


class FakeWebSearchService:
    def __init__(self, results_by_query):
        self.results_by_query = results_by_query
        self.calls = []

    def search(self, query, limit):
        self.calls.append((query, limit))
        return list(self.results_by_query.get(query, []))


class FakeWebPageFetcher:
    def __init__(self, pages_by_url, failures=None):
        self.pages_by_url = pages_by_url
        self.failures = set(failures or [])
        self.calls = []

    def fetch(self, result):
        self.calls.append(result)
        if result.url in self.failures:
            raise RuntimeError("fetch failed")
        return self.pages_by_url[result.url]


class FakeWebSearchAggregator:
    def __init__(self):
        self.calls = []

    def aggregate(self, pages, limit):
        self.calls.append((list(pages), limit))
        return WebSearchContext.primary_only(list(pages))


class FakeWebSearchQueryPlanner:
    def __init__(self, planned):
        self.planned = planned

    def plan(self, query):
        return list(self.planned)


class WebSearchOrchestratorTest(unittest.TestCase):
    def test_search_fetches_page_content_for_raw_results(self):
        raw = WebSearchResult("Title", "https://example.com", "Snippet", "2026-04-01")
        page = WebSearchPage("Title", "https://example.com", "Snippet", "2026-04-01", "Fetched content")
        service = FakeWebSearchService({"spring ai": [raw]})
        aggregator = FakeWebSearchAggregator()
        orchestrator = WebSearchOrchestrator(
            service,
            FakeWebPageFetcher({"https://example.com": page}),
            FakeWebSearchQueryPlanner(["spring ai"]),
            aggregator,
        )

        context = orchestrator.search("spring ai", 3)

        self.assertEqual([("spring ai", 3)], service.calls)
        self.assertEqual("Fetched content", context.primary_results[0].content)
        self.assertEqual([([page], 3)], aggregator.calls)

    def test_search_expands_queries_and_removes_duplicate_urls(self):
        duplicated = WebSearchResult("Title", "https://example.com", "Snippet", "2026-04-01")
        unique = WebSearchResult("Another", "https://example.com/2", "Snippet 2", "2026-04-02")
        duplicated_page = WebSearchPage("Title", "https://example.com", "Snippet", "2026-04-01", "Fetched content")
        unique_page = WebSearchPage("Another", "https://example.com/2", "Snippet 2", "2026-04-02", "Fetched content 2")
        service = FakeWebSearchService({"spring ai": [duplicated], "spring ai latest": [duplicated, unique]})
        orchestrator = WebSearchOrchestrator(
            service,
            FakeWebPageFetcher({"https://example.com": duplicated_page, "https://example.com/2": unique_page}),
            FakeWebSearchQueryPlanner(["spring ai", "spring ai latest"]),
            FakeWebSearchAggregator(),
        )

        context = orchestrator.search("spring ai", 3)

        self.assertEqual([("spring ai", 3), ("spring ai latest", 3)], service.calls)
        self.assertEqual(["https://example.com", "https://example.com/2"], [page.url for page in context.primary_results])

    def test_search_uses_fallback_page_when_fetch_fails(self):
        raw = WebSearchResult("Title", "https://example.com", "Snippet", "2026-04-01")
        orchestrator = WebSearchOrchestrator(
            FakeWebSearchService({"spring ai": [raw]}),
            FakeWebPageFetcher({}, failures=["https://example.com"]),
            FakeWebSearchQueryPlanner(["spring ai"]),
            FakeWebSearchAggregator(),
        )

        context = orchestrator.search("spring ai", None)

        self.assertEqual(WebSearchPage("Title", "https://example.com", "Snippet", "2026-04-01", "Snippet"), context.primary_results[0])


class FakeProvider:
    def __init__(self, results=None, error: Exception | None = None):
        self.results = results or []
        self.error = error
        self.calls = []

    def search(self, provider, query, limit, timeout_seconds):
        self.calls.append((provider, query, limit, timeout_seconds))
        if self.error is not None:
            raise self.error
        return list(self.results)


class WebSearchServiceTest(unittest.TestCase):
    def test_search_requires_feature_flag(self):
        service = WebSearchService(WebSearchProperties(enabled=False), providers={"brave": FakeProvider()})

        with self.assertRaisesRegex(RuntimeError, "Web search is disabled. Set REI_WEB_SEARCH_ENABLED=true to enable it."):
            service.search("spring ai", 3)

    def test_search_dispatches_configured_providers_and_deduplicates_urls(self):
        duck_result = WebSearchResult("Duck", "https://example.com/duck", "duck", None)
        duplicate = WebSearchResult("Duplicate", "https://example.com/shared", "duck", None)
        brave_result = WebSearchResult("Brave", "https://example.com/brave", "brave", "2026-04-01")
        duck = FakeProvider([duck_result, duplicate])
        brave = FakeProvider([duplicate, brave_result])
        properties = WebSearchProperties(
            enabled=True,
            timeout_seconds=7,
            max_results=2,
            providers=[
                ProviderProperties("duckduckgo", "https://html.duckduckgo.com/html/"),
                ProviderProperties("brave", "https://api.search.brave.com/res/v1/web/search", "key"),
            ],
        )
        service = WebSearchService(properties, providers={"duckduckgo": duck, "brave": brave})

        results = service.search("spring ai", 99)

        self.assertEqual([duck_result, duplicate, brave_result], results)
        self.assertEqual("spring ai", duck.calls[0][1])
        self.assertEqual(2, duck.calls[0][2])
        self.assertEqual(7, duck.calls[0][3])
        self.assertEqual(2, brave.calls[0][2])

    def test_search_falls_back_to_later_provider_when_earlier_fails(self):
        brave_result = WebSearchResult("Brave", "https://example.com/brave", "brave", "2026-04-01")
        service = WebSearchService(
            WebSearchProperties(
                enabled=True,
                providers=[
                    ProviderProperties("unsupported", "https://example.com"),
                    ProviderProperties("brave", "https://api.search.brave.com/res/v1/web/search", "key"),
                ],
            ),
            providers={"unsupported": FakeProvider(error=RuntimeError("boom")), "brave": FakeProvider([brave_result])},
        )

        self.assertEqual([brave_result], service.search("spring ai", 2))

    def test_search_raises_first_provider_error_when_no_results(self):
        service = WebSearchService(
            WebSearchProperties(enabled=True, providers=[ProviderProperties("brave", "https://api.search.brave.com/res/v1/web/search", "key")]),
            providers={"brave": FakeProvider(error=RuntimeError("boom"))},
        )

        with self.assertRaisesRegex(RuntimeError, "boom"):
            service.search("spring ai", 2)

    def test_configured_providers_requires_at_least_one_valid_provider(self):
        service = WebSearchService(WebSearchProperties(enabled=True, providers=[ProviderProperties("", "", "")]))

        with self.assertRaisesRegex(RuntimeError, "No web search providers are configured."):
            service.configured_providers()


class WebSearchToolsTest(unittest.TestCase):
    def test_web_search_delegates_to_service(self):
        result = WebSearchResult("Title", "https://example.com", "Snippet", None)
        service = FakeWebSearchService({"spring ai": [result]})
        tools = WebSearchTools(service)

        self.assertEqual([result], tools.web_search("spring ai", 3))
        self.assertEqual([("spring ai", 3)], service.calls)


if __name__ == "__main__":
    unittest.main()
