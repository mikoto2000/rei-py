from __future__ import annotations

import io
import unittest

from rei.commands import CommandRegistry
from rei.search_commands import register_search_commands
from rei.web_search import WebSearchContext, WebSearchPage


class FakeWebSearchOrchestrator:
    def __init__(self, context):
        self.context = context
        self.calls = []

    def search(self, query, limit):
        self.calls.append((query, limit))
        return self.context


class SearchCommandTest(unittest.TestCase):
    def test_search_command_prints_web_results_and_sources(self):
        context = WebSearchContext(
            primary_results=[
                WebSearchPage(
                    "Spring AI Docs",
                    "https://docs.example.com/news",
                    "latest update",
                    "2026-03-31",
                    "Spring AI fetched content",
                )
            ],
            secondary_results=[WebSearchPage("Blog", "https://example.com/blog", "blog snippet", None, "Less trusted content")],
        )
        orchestrator = FakeWebSearchOrchestrator(context)
        registry = CommandRegistry()
        register_search_commands(registry, orchestrator)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/search --web-top-k 2 spring ai", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("spring ai", 2)], orchestrator.calls)
        output = stdout.getvalue()
        self.assertIn("Web 一次情報:", output)
        self.assertIn("Spring AI Docs", output)
        self.assertIn("Web 補足情報:", output)
        self.assertIn("Less trusted content", output)
        self.assertIn("=== sources ===", output)
        self.assertIn("https://example.com/blog", output)

    def test_search_command_reports_web_search_errors(self):
        class FailingOrchestrator:
            def search(self, query, limit):
                raise RuntimeError("Web search is disabled")

        registry = CommandRegistry()
        register_search_commands(registry, FailingOrchestrator())
        stderr = io.StringIO()

        exit_code = registry.dispatch("/search spring ai", stdout=io.StringIO(), stderr=stderr)

        self.assertEqual(1, exit_code)
        self.assertIn("[error] 検索結果の取得に失敗しました: Web search is disabled", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
