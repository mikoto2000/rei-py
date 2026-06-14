from __future__ import annotations

import unittest
from pathlib import Path
import threading
import time

from rei.vector_document import (
    AsyncVectorDocumentService,
    OverlappingTokenTextSplitter,
    SqliteVectorStore,
    VectorDocumentSimilarityAdapter,
    VectorDocumentEntry,
    VectorDocumentSearchResult,
    VectorDocumentService,
)
from tests.database_fixtures import temporary_sqlite_database


class OverlappingTokenTextSplitterTest(unittest.TestCase):
    def test_split_creates_overlapping_chunks(self):
        splitter = OverlappingTokenTextSplitter(chunk_size=6, chunk_overlap=2)

        chunks = splitter.split_text("zero one two three four five six seven eight nine")

        self.assertGreaterEqual(len(chunks), 2)
        first_tokens = chunks[0].split()
        second_tokens = chunks[1].split()
        self.assertEqual(first_tokens[-2:], second_tokens[:2])

    def test_blank_text_returns_empty_list(self):
        self.assertEqual([], OverlappingTokenTextSplitter(6, 2).split_text("   "))

    def test_invalid_chunk_size_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "chunkSize"):
            OverlappingTokenTextSplitter(0, 0)

    def test_negative_overlap_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "chunkOverlap"):
            OverlappingTokenTextSplitter(10, -1)

    def test_overlap_greater_than_or_equal_to_chunk_size_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "chunkOverlap"):
            OverlappingTokenTextSplitter(10, 10)


class SqliteVectorStoreSchemaTest(unittest.TestCase):
    def test_initialize_schema_creates_document_and_chunk_tables(self):
        with temporary_sqlite_database() as database:
            store = SqliteVectorStore(database.factory)
            store.initialize_schema()

            with database.factory.connect() as connection:
                document_columns = {
                    row[1]
                    for row in connection.execute("PRAGMA table_info(vector_documents)").fetchall()
                }
                chunk_columns = {
                    row[1]
                    for row in connection.execute("PRAGMA table_info(vector_document_chunks)").fetchall()
                }
                indexes = {
                    row[1]
                    for row in connection.execute("PRAGMA index_list(vector_document_chunks)").fetchall()
                }

        self.assertEqual({"doc_id", "source", "chunk_count", "ingested_at"}, document_columns)
        self.assertEqual(
            {
                "chunk_id",
                "doc_id",
                "chunk_index",
                "chunk_text",
                "metadata_json",
                "embedding_json",
                "source",
                "ingested_at",
            },
            chunk_columns,
        )
        self.assertIn("idx_vector_document_chunks_source", indexes)
        self.assertIn("idx_vector_document_chunks_doc_id", indexes)


class FakeEmbeddingClient:
    def __init__(self, embeddings_by_text):
        self.embeddings_by_text = embeddings_by_text
        self.calls = []

    def embed_text(self, text):
        self.calls.append(text)
        return self.embeddings_by_text[text]

    def embed_texts(self, texts):
        self.calls.extend(texts)
        return [self.embeddings_by_text[text] for text in texts]


class SqliteVectorStoreSearchTest(unittest.TestCase):
    def test_search_returns_chunks_ordered_by_cosine_similarity(self):
        with temporary_sqlite_database() as database:
            store = SqliteVectorStore(database.factory)
            store.initialize_schema()
            store.replace_document_chunks(
                doc_id="doc-1",
                source="/tmp/docs/spec.md",
                ingested_at="2026-03-28T00:00:00Z",
                chunks=[
                    ("doc-1-0", 0, "alpha content", [1.0, 0.0]),
                    ("doc-1-1", 1, "beta content", [0.0, 1.0]),
                ],
            )

            results = store.search("alpha", FakeEmbeddingClient({"alpha": [1.0, 0.0]}), top_k=2)

        self.assertEqual(
            [
                VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 1.0, "alpha content"),
                VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 1, 0.0, "beta content"),
            ],
            results,
        )

    def test_search_applies_threshold_and_source_filter(self):
        with temporary_sqlite_database() as database:
            store = SqliteVectorStore(database.factory)
            store.initialize_schema()
            store.replace_document_chunks(
                doc_id="doc-1",
                source="/tmp/docs/spec.md",
                ingested_at="2026-03-28T00:00:00Z",
                chunks=[("doc-1-0", 0, "alpha content", [1.0, 0.0])],
            )
            store.replace_document_chunks(
                doc_id="doc-2",
                source="/tmp/docs/other.md",
                ingested_at="2026-03-28T00:00:00Z",
                chunks=[("doc-2-0", 0, "other content", [0.0, 1.0])],
            )

            results = store.search(
                "alpha",
                FakeEmbeddingClient({"alpha": [1.0, 0.0]}),
                top_k=5,
                threshold=0.5,
                source="/tmp/docs/spec.md",
            )

        self.assertEqual([VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 1.0, "alpha content")], results)

    def test_search_uses_lexical_score_to_break_vector_ties(self):
        with temporary_sqlite_database() as database:
            store = SqliteVectorStore(database.factory)
            store.initialize_schema()
            store.replace_document_chunks(
                doc_id="doc-1",
                source="/tmp/docs/spec.md",
                ingested_at="2026-03-28T00:00:00Z",
                chunks=[
                    ("doc-1-0", 0, "unrelated content", [1.0, 0.0]),
                    ("doc-1-1", 1, "spring ai tool calling", [1.0, 0.0]),
                ],
            )

            results = store.search("spring ai", FakeEmbeddingClient({"spring ai": [1.0, 0.0]}), top_k=2)

        self.assertEqual([1, 0], [result.chunk_index for result in results])
        self.assertGreater(results[0].score, results[1].score)

    def test_search_returns_chunk_id_and_metadata(self):
        with temporary_sqlite_database() as database:
            store = SqliteVectorStore(database.factory)
            store.initialize_schema()
            store.replace_document_chunks(
                doc_id="doc-1",
                source="/tmp/docs/spec.md",
                ingested_at="2026-03-28T00:00:00Z",
                chunks=[("doc-1-0", 0, "alpha content", [1.0, 0.0])],
            )

            result = store.search("alpha", FakeEmbeddingClient({"alpha": [1.0, 0.0]}), top_k=1)[0]

        self.assertEqual("doc-1-0", result.chunk_id)
        self.assertEqual(
            {
                "docId": "doc-1",
                "source": "/tmp/docs/spec.md",
                "chunkIndex": 0,
                "ingestedAt": "2026-03-28T00:00:00Z",
            },
            result.metadata,
        )

    def test_search_results_are_compatible_when_sqlite_vec_loader_is_configured(self):
        class NoopLoader:
            def load(self, connection):
                connection.execute("SELECT 1")

        with temporary_sqlite_database() as database:
            from rei.database import SqliteConnectionFactory

            factory = SqliteConnectionFactory(database.path, extension_loader=NoopLoader())
            store = SqliteVectorStore(factory)
            store.initialize_schema()
            store.replace_document_chunks(
                doc_id="doc-1",
                source="/tmp/docs/spec.md",
                ingested_at="2026-03-28T00:00:00Z",
                chunks=[("doc-1-0", 0, "spring ai content", [1.0, 0.0])],
            )

            results = store.search("spring ai", FakeEmbeddingClient({"spring ai": [1.0, 0.0]}), top_k=1)

        self.assertEqual("doc-1", results[0].doc_id)
        self.assertEqual("spring ai content", results[0].snippet)


class VectorDocumentServiceTest(unittest.TestCase):
    def test_add_list_search_and_delete_documents(self):
        with temporary_sqlite_database() as database:
            document = database.path.parent / "spring-ai.txt"
            document.write_text("Spring AI guide for building AI assistants.", encoding="utf-8")
            embedding_client = FakeEmbeddingClient(
                {
                    "Spring AI guide for building AI assistants.": [1.0, 0.0],
                    "spring ai": [1.0, 0.0],
                }
            )
            store = SqliteVectorStore(database.factory)
            service = VectorDocumentService(
                store,
                embedding_client,
                splitter=OverlappingTokenTextSplitter(100, 0),
                id_factory=lambda: "doc-1",
                now_factory=lambda: "2026-03-28T00:00:00Z",
            )
            service.initialize_schema()

            added = service.add([str(document)])
            entries = service.list()
            results = service.search("spring ai", top_k=3, threshold=None, source=None)
            deleted = service.delete_by_doc_id("doc-1")

        self.assertEqual([VectorDocumentEntry("doc-1", str(document.resolve()), 1, "2026-03-28T00:00:00Z")], added)
        self.assertEqual(added, entries)
        self.assertEqual("Spring AI guide for building AI assistants.", results[0].snippet)
        self.assertTrue(deleted)

    def test_add_replaces_existing_document_with_same_source(self):
        with temporary_sqlite_database() as database:
            document = database.path.parent / "spring-ai.txt"
            document.write_text("first version", encoding="utf-8")
            embedding_client = FakeEmbeddingClient(
                {
                    "first version": [1.0, 0.0],
                    "second version": [0.0, 1.0],
                    "second": [0.0, 1.0],
                }
            )
            ids = iter(["doc-1", "doc-2"])
            service = VectorDocumentService(
                SqliteVectorStore(database.factory),
                embedding_client,
                splitter=OverlappingTokenTextSplitter(100, 0),
                id_factory=lambda: next(ids),
                now_factory=lambda: "2026-03-28T00:00:00Z",
            )
            service.initialize_schema()
            first = service.add([str(document)])[0]
            document.write_text("second version", encoding="utf-8")

            second = service.add([str(document)])[0]
            entries = service.list()
            results = service.search("second", top_k=3, threshold=None, source=None)

        self.assertNotEqual(first.doc_id, second.doc_id)
        self.assertEqual([second], entries)
        self.assertEqual("doc-2", results[0].doc_id)


class FakeSlowVectorDocumentService:
    def __init__(self, block_event=None, error=None):
        self.block_event = block_event
        self.error = error
        self.calls = []

    def add(self, documents):
        self.calls.append(list(documents))
        if self.block_event is not None:
            self.block_event.wait(timeout=2)
        if self.error is not None:
            raise self.error
        return [VectorDocumentEntry("doc-1", "docs/spec.md", 1, "2026-03-28T00:00:00Z")]


class AsyncVectorDocumentServiceTest(unittest.TestCase):
    def test_add_async_runs_embedding_in_background_and_tracks_active_count(self):
        block_event = threading.Event()
        vector_service = FakeSlowVectorDocumentService(block_event)
        service = AsyncVectorDocumentService(vector_service)

        thread = service.add_async(["docs/spec.md"])
        time.sleep(0.05)

        self.assertTrue(service.has_active_embeddings())
        block_event.set()
        thread.join(timeout=2)

        self.assertFalse(service.has_active_embeddings())
        self.assertEqual([["docs/spec.md"]], vector_service.calls)
        self.assertEqual([], service.errors)

    def test_add_async_records_error_and_clears_active_count(self):
        vector_service = FakeSlowVectorDocumentService(error=RuntimeError("boom"))
        service = AsyncVectorDocumentService(vector_service)

        thread = service.add_async(["docs/spec.md"])
        thread.join(timeout=2)

        self.assertFalse(service.has_active_embeddings())
        self.assertEqual(["boom"], [str(error) for error in service.errors])


class FakeSearchableVectorDocumentService:
    def __init__(self, results):
        self.results = results
        self.calls = []

    def search(self, query, top_k, threshold, source):
        self.calls.append((query, top_k, threshold, source))
        return self.results


class VectorDocumentSimilarityAdapterTest(unittest.TestCase):
    def test_similarity_search_returns_briefing_document_dicts(self):
        result = VectorDocumentSearchResult("doc-1", "/tmp/docs/spec.md", 0, 0.91, "Spring AI guide")
        service = FakeSearchableVectorDocumentService([result])
        adapter = VectorDocumentSimilarityAdapter(service)

        actual = adapter.similarity_search("spring ai", top_k=3)

        self.assertEqual(
            [
                {
                    "source": "/tmp/docs/spec.md",
                    "text": "Spring AI guide",
                    "score": 0.91,
                    "docId": "doc-1",
                    "chunkIndex": 0,
                }
            ],
            actual,
        )
        self.assertEqual([("spring ai", 3, None, None)], service.calls)


if __name__ == "__main__":
    unittest.main()
