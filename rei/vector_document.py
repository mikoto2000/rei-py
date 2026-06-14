from __future__ import annotations

import json
import math
from dataclasses import dataclass, field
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
class VectorDocumentSearchResult:
    doc_id: str
    source: str
    chunk_index: int
    score: float
    snippet: str
    chunk_id: str = field(default="", compare=False)
    metadata: dict[str, Any] | None = field(default=None, compare=False)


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

    def replace_document_chunks(
        self,
        *,
        doc_id: str,
        source: str,
        ingested_at: str,
        chunks: list[tuple[str, int, str, list[float]]],
    ) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute("DELETE FROM vector_document_chunks WHERE doc_id = ?", (doc_id,))
            connection.execute("DELETE FROM vector_documents WHERE doc_id = ?", (doc_id,))
            connection.execute(
                "INSERT INTO vector_documents(doc_id, source, chunk_count, ingested_at) VALUES (?, ?, ?, ?)",
                (doc_id, source, len(chunks), ingested_at),
            )
            for chunk_id, chunk_index, chunk_text, embedding in chunks:
                metadata = {
                    "docId": doc_id,
                    "source": source,
                    "chunkIndex": chunk_index,
                    "ingestedAt": ingested_at,
                }
                connection.execute(
                    """
                    INSERT INTO vector_document_chunks(
                        chunk_id, doc_id, chunk_index, chunk_text, metadata_json, embedding_json, source, ingested_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        chunk_id,
                        doc_id,
                        chunk_index,
                        chunk_text,
                        json.dumps(metadata, ensure_ascii=False),
                        json.dumps(_normalize_embedding(embedding)),
                        source,
                        ingested_at,
                    ),
                )
            connection.commit()

    def search(
        self,
        query: str,
        embedding_client: Any,
        *,
        top_k: int,
        threshold: float | None = None,
        source: str | None = None,
    ) -> list[VectorDocumentSearchResult]:
        query_embedding = _normalize_embedding(embedding_client.embed_text(query))
        query_terms = _query_terms(query)
        params: list[Any] = []
        sql = "SELECT doc_id, source, chunk_index, chunk_text, embedding_json, chunk_id, metadata_json FROM vector_document_chunks"
        if source is not None:
            sql += " WHERE source = ?"
            params.append(source)
        with self.connection_factory.connect() as connection:
            rows = connection.execute(sql, params).fetchall()
        results = []
        for row in rows:
            vector_score = _cosine_similarity(query_embedding, json.loads(row[4]))
            lexical_score = _lexical_score(row[3], query_terms)
            score = vector_score if not query_terms else (vector_score * 0.8) + (lexical_score * 0.2)
            if threshold is not None and score < threshold:
                continue
            results.append(
                VectorDocumentSearchResult(
                    doc_id=row[0],
                    source=row[1],
                    chunk_index=int(row[2]),
                    score=score,
                    snippet=row[3],
                    chunk_id=row[5],
                    metadata=json.loads(row[6]),
                )
            )
        return sorted(results, key=lambda result: (-result.score, result.doc_id, result.chunk_index))[: max(1, top_k)]


def _normalize_embedding(embedding: list[float]) -> list[float]:
    if embedding is None or not embedding:
        raise ValueError("embedding が空です")
    norm = math.sqrt(sum(float(value) * float(value) for value in embedding))
    if norm == 0:
        return [float(value) for value in embedding]
    return [float(value) / norm for value in embedding]


def _cosine_similarity(left: list[float], right: list[float]) -> float:
    if len(left) != len(right):
        raise ValueError("embedding 次元が一致しません")
    return sum(float(a) * float(b) for a, b in zip(left, right))


def _query_terms(query: str) -> list[str]:
    return [term.lower() for term in (query or "").split() if term.strip()]


def _lexical_score(text: str, query_terms: list[str]) -> float:
    if not query_terms:
        return 0.0
    lower = (text or "").lower()
    matched = sum(1 for term in query_terms if term in lower)
    return matched / len(query_terms)
