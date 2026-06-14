from __future__ import annotations

import io
import unittest

from rei.commands import CommandRegistry
from rei.search_commands import register_search_commands
from rei.search_knowledge import SearchKnowledgeResult
from rei.vector_document import VectorDocumentSearchResult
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

    def test_search_command_prints_vector_and_web_results_when_search_knowledge_service_is_used(self):
        class FakeSearchKnowledgeService:
            def __init__(self):
                self.calls = []

            def search(self, query, vector_top_k, web_top_k, threshold, source):
                self.calls.append((query, vector_top_k, web_top_k, threshold, source))
                return SearchKnowledgeResult(
                    query,
                    [VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 0.91, "Spring AI guide")],
                    WebSearchContext.primary_only(
                        [WebSearchPage("Spring AI Docs", "https://docs.example.com", "snippet", None, "content")]
                    ),
                    web_search_skipped_message=None,
                )

        service = FakeSearchKnowledgeService()
        registry = CommandRegistry()
        register_search_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/search --vector-top-k 3 --web-top-k 2 --threshold 0.4 --source /tmp/docs/spec.md spring ai",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual([("spring ai", 3, 2, 0.4, "/tmp/docs/spec.md")], service.calls)
        output = stdout.getvalue()
        self.assertIn("ベクトルストア検索結果:", output)
        self.assertIn("source=/tmp/docs/spec.md | docId=doc-1 | chunk=0 | score=0.910 | snippet=Spring AI guide", output)
        self.assertIn("Web 一次情報:", output)
        self.assertIn("https://docs.example.com", output)

    def test_search_command_prints_web_search_skipped_message(self):
        class FakeSearchKnowledgeService:
            def search(self, query, vector_top_k, web_top_k, threshold, source):
                return SearchKnowledgeResult(
                    query,
                    [],
                    WebSearchContext.primary_only([]),
                    web_search_skipped_message="Web search is disabled.",
                )

        registry = CommandRegistry()
        register_search_commands(registry, FakeSearchKnowledgeService())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/search spring ai", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertIn("[web search skipped] Web search is disabled.", stdout.getvalue())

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

    def test_search_command_formats_cancellation(self):
        class CancelledOrchestrator:
            def search(self, query, limit):
                raise KeyboardInterrupt()

        registry = CommandRegistry()
        register_search_commands(registry, CancelledOrchestrator())
        stderr = io.StringIO()

        exit_code = registry.dispatch("/search spring ai", stdout=io.StringIO(), stderr=stderr)

        self.assertEqual(0, exit_code)
        self.assertEqual("[cancelled]\n", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
