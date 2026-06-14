from __future__ import annotations

import unittest

from rei.vector_document import OverlappingTokenTextSplitter, SqliteVectorStore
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


if __name__ == "__main__":
    unittest.main()
