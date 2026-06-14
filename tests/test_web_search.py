from __future__ import annotations

import unittest

from rei.web_search import ProviderProperties, WebSearchProperties, WebSearchResult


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


if __name__ == "__main__":
    unittest.main()
