from __future__ import annotations

import unittest

from rei.vector_document import VectorDocumentEntry, VectorDocumentSearchResult
from rei.vector_document_tools import VectorDocumentTools


class FakeVectorDocumentService:
    def __init__(self):
        self.calls = []

    def add(self, sources):
        self.calls.append(("add", sources))
        return [VectorDocumentEntry("doc-1", "/tmp/docs/spec.md", 2, "2026-03-28T00:00:00Z")]

    def search(self, query, top_k, threshold, source):
        self.calls.append(("search", query, top_k, threshold, source))
        return [VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 0.91, "Spring AI guide")]

    def list(self):
        self.calls.append(("list",))
        return [VectorDocumentEntry("doc-1", "/tmp/docs/spec.md", 2, "2026-03-28T00:00:00Z")]

    def delete_by_doc_id(self, doc_id):
        self.calls.append(("delete_by_doc_id", doc_id))
        return True

    def delete_by_source(self, source):
        self.calls.append(("delete_by_source", source))
        return 1


class VectorDocumentToolsTest(unittest.TestCase):
    def test_vector_document_add_delegates_to_service(self):
        service = FakeVectorDocumentService()
        tools = VectorDocumentTools(service)

        actual = tools.vector_document_add(["/tmp/docs/spec.md"])

        self.assertEqual([VectorDocumentEntry("doc-1", "/tmp/docs/spec.md", 2, "2026-03-28T00:00:00Z")], actual)
        self.assertEqual([("add", ["/tmp/docs/spec.md"])], service.calls)

    def test_vector_document_search_delegates_to_service(self):
        service = FakeVectorDocumentService()
        tools = VectorDocumentTools(service)

        actual = tools.vector_document_search("spring ai", 3, 0.4, "/tmp/docs/spec.md")

        self.assertEqual([VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 0.91, "Spring AI guide")], actual)
        self.assertEqual([("search", "spring ai", 3, 0.4, "/tmp/docs/spec.md")], service.calls)

    def test_vector_document_list_delegates_to_service(self):
        service = FakeVectorDocumentService()
        tools = VectorDocumentTools(service)

        actual = tools.vector_document_list()

        self.assertEqual([VectorDocumentEntry("doc-1", "/tmp/docs/spec.md", 2, "2026-03-28T00:00:00Z")], actual)
        self.assertEqual([("list",)], service.calls)

    def test_vector_document_delete_by_doc_id_delegates_to_service(self):
        service = FakeVectorDocumentService()
        tools = VectorDocumentTools(service)

        actual = tools.vector_document_delete_by_doc_id("doc-1")

        self.assertTrue(actual)
        self.assertEqual([("delete_by_doc_id", "doc-1")], service.calls)

    def test_vector_document_delete_by_source_delegates_to_service(self):
        service = FakeVectorDocumentService()
        tools = VectorDocumentTools(service)

        actual = tools.vector_document_delete_by_source("/tmp/docs/spec.md")

        self.assertEqual(1, actual)
        self.assertEqual([("delete_by_source", "/tmp/docs/spec.md")], service.calls)


if __name__ == "__main__":
    unittest.main()
