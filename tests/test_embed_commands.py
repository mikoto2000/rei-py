from __future__ import annotations

import io
import unittest

from rei.commands import CommandRegistry
from rei.embed_commands import register_embed_commands
from rei.vector_document import VectorDocumentEntry, VectorDocumentSearchResult


class FakeVectorDocumentService:
    def __init__(self):
        self.add_calls = []
        self.search_calls = []
        self.delete_doc_ids = []
        self.delete_sources = []
        self.entries = []
        self.results = []

    def add(self, documents):
        self.add_calls.append(list(documents))
        return list(self.entries)

    def search(self, query, top_k, threshold, source):
        self.search_calls.append((query, top_k, threshold, source))
        return list(self.results)

    def list(self):
        return list(self.entries)

    def delete_by_doc_id(self, doc_id):
        self.delete_doc_ids.append(doc_id)
        return True

    def delete_by_source(self, source):
        self.delete_sources.append(source)
        return 2


class EmbedCommandTest(unittest.TestCase):
    def test_add_command_adds_documents_and_prints_entries(self):
        service = FakeVectorDocumentService()
        service.entries = [VectorDocumentEntry("doc-1", "/tmp/docs/spec.md", 3, "2026-03-28T00:00:00Z")]
        registry = CommandRegistry()
        register_embed_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/embed add docs/spec.md", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([["docs/spec.md"]], service.add_calls)
        self.assertIn("追加: doc-1 | /tmp/docs/spec.md | chunks=3", stdout.getvalue())

    def test_search_command_prints_hits(self):
        service = FakeVectorDocumentService()
        service.results = [VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 0.91, "Spring AI guide")]
        registry = CommandRegistry()
        register_embed_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/embed search --top-k 2 --threshold 0.4 --source /tmp/docs/spec.md spring ai",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual([("spring ai", 2, 0.4, "/tmp/docs/spec.md")], service.search_calls)
        self.assertIn("score=0.910", stdout.getvalue())
        self.assertIn("Spring AI guide", stdout.getvalue())

    def test_list_command_prints_documents_grouped_by_source(self):
        service = FakeVectorDocumentService()
        service.entries = [
            VectorDocumentEntry("doc-1", "/tmp/docs/spec.md", 3, "2026-03-28T00:00:00Z"),
            VectorDocumentEntry("doc-2", "/tmp/docs/spec.md", 2, "2026-03-29T00:00:00Z"),
            VectorDocumentEntry("doc-3", "/tmp/docs/other.md", 1, "2026-03-27T00:00:00Z"),
        ]
        registry = CommandRegistry()
        register_embed_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/embed list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertIn("/tmp/docs/spec.md | docs=2 | chunks=5 | latest=2026-03-29T00:00:00Z", stdout.getvalue())
        self.assertIn("/tmp/docs/other.md | docs=1 | chunks=1 | latest=2026-03-27T00:00:00Z", stdout.getvalue())

    def test_delete_command_supports_doc_id_and_source(self):
        service = FakeVectorDocumentService()
        registry = CommandRegistry()
        register_embed_commands(registry, service)
        stdout = io.StringIO()

        self.assertEqual(0, registry.dispatch("/embed delete --doc-id doc-1", stdout=stdout, stderr=io.StringIO()))
        self.assertEqual(0, registry.dispatch("/embed delete --source /tmp/docs/spec.md", stdout=stdout, stderr=io.StringIO()))

        self.assertEqual(["doc-1"], service.delete_doc_ids)
        self.assertEqual(["/tmp/docs/spec.md"], service.delete_sources)
        self.assertIn("削除: doc-1", stdout.getvalue())
        self.assertIn("削除: /tmp/docs/spec.md | docs=2", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
