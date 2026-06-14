from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class OverlappingTokenTextSplitter:
    chunk_size: int
    chunk_overlap: int

    def __post_init__(self):
        if self.chunk_size <= 0:
            raise ValueError("chunkSize must be greater than zero")
        if self.chunk_overlap < 0:
            raise ValueError("chunkOverlap must be zero or greater")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunkOverlap must be smaller than chunkSize")

    def split_text(self, text: str | None) -> list[str]:
        if text is None or not text.strip():
            return []
        tokens = text.split()
        if not tokens:
            return []
        chunks = []
        step = max(1, self.chunk_size - self.chunk_overlap)
        for start in range(0, len(tokens), step):
            chunk = " ".join(tokens[start : start + self.chunk_size]).strip()
            if chunk:
                chunks.append(chunk)
            if start + self.chunk_size >= len(tokens):
                break
        return chunks


@dataclass(frozen=True)
class SqliteVectorStore:
    connection_factory: Any

    def initialize_schema(self) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS vector_documents (
                    doc_id TEXT PRIMARY KEY,
                    source TEXT NOT NULL,
                    chunk_count INTEGER NOT NULL,
                    ingested_at TEXT NOT NULL
                )
                """
            )
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS vector_document_chunks (
                    chunk_id TEXT PRIMARY KEY,
                    doc_id TEXT NOT NULL,
                    chunk_index INTEGER NOT NULL,
                    chunk_text TEXT NOT NULL,
                    metadata_json TEXT NOT NULL,
                    embedding_json TEXT NOT NULL,
                    source TEXT NOT NULL,
                    ingested_at TEXT NOT NULL,
                    FOREIGN KEY(doc_id) REFERENCES vector_documents(doc_id) ON DELETE CASCADE
                )
                """
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_vector_document_chunks_source ON vector_document_chunks(source)"
            )
            connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_vector_document_chunks_doc_id ON vector_document_chunks(doc_id)"
            )
            connection.commit()
