from __future__ import annotations

import unittest

from rei.search_knowledge import SearchKnowledgeService, SearchKnowledgeTools
from rei.vector_document import VectorDocumentSearchResult
from rei.web_search import WebSearchContext, WebSearchPage


class FakeVectorDocumentService:
    def __init__(self, results):
        self.results = results
        self.calls = []

    def search(self, query, top_k, threshold, source):
        self.calls.append((query, top_k, threshold, source))
        return self.results


class FakeWebSearchOrchestrator:
    def __init__(self, context=None, error=None):
        self.context = context
        self.error = error
        self.calls = []

    def search(self, query, limit):
        self.calls.append((query, limit))
        if self.error is not None:
            raise self.error
        return self.context


class SearchKnowledgeServiceTest(unittest.TestCase):
    def test_search_combines_vector_results_and_web_context(self):
        vector_result = VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 0.91, "Spring AI guide")
        web_context = WebSearchContext.primary_only(
            [WebSearchPage("Spring AI", "https://example.com", "snippet", "2026-03-28", "content")]
        )
        vector_service = FakeVectorDocumentService([vector_result])
        web_orchestrator = FakeWebSearchOrchestrator(web_context)
        service = SearchKnowledgeService(vector_service, web_orchestrator)

        result = service.search("spring ai", 3, 5, 0.4, "/tmp/docs/spec.md")

        self.assertEqual("spring ai", result.query)
        self.assertEqual([vector_result], result.vector_results)
        self.assertEqual(web_context, result.web_context)
        self.assertIsNone(result.web_search_skipped_message)
        self.assertEqual([("spring ai", 3, 0.4, "/tmp/docs/spec.md")], vector_service.calls)
        self.assertEqual([("spring ai", 5)], web_orchestrator.calls)

    def test_search_keeps_vector_results_when_web_search_is_disabled(self):
        vector_result = VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 0.91, "Spring AI guide")
        service = SearchKnowledgeService(
            FakeVectorDocumentService([vector_result]),
            FakeWebSearchOrchestrator(error=RuntimeError("Web search is disabled.")),
        )

        result = service.search("spring ai", None, None, None, None)

        self.assertEqual([vector_result], result.vector_results)
        self.assertEqual([], result.web_context.all_results())
        self.assertEqual("Web search is disabled.", result.web_search_skipped_message)


class SearchKnowledgeToolsTest(unittest.TestCase):
    def test_search_knowledge_formats_vector_and_web_results_for_agent_context(self):
        vector_result = VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 0.91, "Spring AI guide")
        web_context = WebSearchContext.primary_only(
            [WebSearchPage("Spring AI", "https://example.com", "snippet", "2026-03-28", "content")]
        )
        service = SearchKnowledgeService(
            FakeVectorDocumentService([vector_result]),
            FakeWebSearchOrchestrator(web_context),
        )
        tools = SearchKnowledgeTools(service)

        actual = tools.search_knowledge("spring ai", 3, 5, 0.4, "/tmp/docs/spec.md")

        self.assertIn("質問:\nspring ai", actual)
        self.assertIn("source=/tmp/docs/spec.md | docId=doc-1 | chunk=0 | score=0.910 | snippet=Spring AI guide", actual)
        self.assertIn("title=Spring AI | url=https://example.com | publishedAt=2026-03-28 | content=content", actual)


if __name__ == "__main__":
    unittest.main()
