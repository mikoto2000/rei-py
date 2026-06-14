from __future__ import annotations

import unittest

from rei.web_search import BraveSearchProvider, DuckDuckGoHtmlProvider, ProviderProperties, WebSearchProperties, WebSearchResult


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


if __name__ == "__main__":
    unittest.main()
