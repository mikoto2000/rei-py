from __future__ import annotations

import json
import math
import threading
from pathlib import Path
from dataclasses import dataclass, field
from typing import Any, Callable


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
class VectorDocumentEntry:
    doc_id: str
    source: str
    chunk_count: int
    ingested_at: str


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

    def replace_by_source(
        self,
        *,
        doc_id: str,
        source: str,
        ingested_at: str,
        chunks: list[tuple[str, int, str, list[float]]],
    ) -> VectorDocumentEntry:
        self.delete_by_source(source)
        self.replace_document_chunks(doc_id=doc_id, source=source, ingested_at=ingested_at, chunks=chunks)
        return VectorDocumentEntry(doc_id, source, len(chunks), ingested_at)

    def list(self) -> list[VectorDocumentEntry]:
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                "SELECT doc_id, source, chunk_count, ingested_at FROM vector_documents ORDER BY ingested_at DESC, doc_id"
            ).fetchall()
        return [VectorDocumentEntry(row[0], row[1], int(row[2]), row[3]) for row in rows]

    def delete_by_doc_id(self, doc_id: str) -> bool:
        with self.connection_factory.connect() as connection:
            cursor = connection.execute("DELETE FROM vector_documents WHERE doc_id = ?", (doc_id,))
            connection.commit()
        return cursor.rowcount > 0

    def delete_by_source(self, source: str) -> int:
        with self.connection_factory.connect() as connection:
            rows = connection.execute("SELECT doc_id FROM vector_documents WHERE source = ?", (source,)).fetchall()
            connection.execute("DELETE FROM vector_documents WHERE source = ?", (source,))
            connection.commit()
        return len(rows)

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


@dataclass(frozen=True)
class VectorDocumentService:
    vector_store: SqliteVectorStore
    embedding_client: Any
    splitter: OverlappingTokenTextSplitter = field(default_factory=lambda: OverlappingTokenTextSplitter(500, 50))
    id_factory: Callable[[], str] | None = None
    now_factory: Callable[[], str] | None = None

    def initialize_schema(self) -> None:
        self.vector_store.initialize_schema()

    def add(self, documents: list[str]) -> list[VectorDocumentEntry]:
        entries = []
        for document_path in documents:
            path = Path(document_path).expanduser().resolve()
            text = path.read_text(encoding="utf-8")
            chunks = self.splitter.split_text(text)
            embeddings = self.embedding_client.embed_texts(chunks)
            doc_id = self._new_doc_id()
            ingested_at = self._now()
            chunk_rows = [
                (f"{doc_id}#{index}", index, chunk, embeddings[index])
                for index, chunk in enumerate(chunks)
            ]
            entries.append(
                self.vector_store.replace_by_source(
                    doc_id=doc_id,
                    source=str(path),
                    ingested_at=ingested_at,
                    chunks=chunk_rows,
                )
            )
        return entries

    def list(self) -> list[VectorDocumentEntry]:
        return self.vector_store.list()

    def search(self, query: str, top_k: int | None, threshold: float | None, source: str | None):
        normalized_source = None if source is None or not str(source).strip() else str(Path(source).expanduser().resolve())
        return self.vector_store.search(
            query,
            self.embedding_client,
            top_k=5 if top_k is None else top_k,
            threshold=threshold,
            source=normalized_source,
        )

    def delete_by_doc_id(self, doc_id: str) -> bool:
        return self.vector_store.delete_by_doc_id(doc_id)

    def delete_by_source(self, source: str) -> int:
        return self.vector_store.delete_by_source(str(Path(source).expanduser().resolve()))

    def _new_doc_id(self) -> str:
        if self.id_factory is not None:
            return self.id_factory()
        import uuid

        return str(uuid.uuid4())

    def _now(self) -> str:
        if self.now_factory is not None:
            return self.now_factory()
        from datetime import datetime, timezone

        return datetime.now(timezone.utc).isoformat()


class AsyncVectorDocumentService:
    def __init__(self, vector_document_service: Any):
        self.vector_document_service = vector_document_service
        self._active_count = 0
        self._lock = threading.Lock()
        self.errors: list[BaseException] = []

    def add_async(self, documents: list[str]) -> threading.Thread:
        with self._lock:
            self._active_count += 1
        thread = threading.Thread(target=self._run_add, args=(list(documents),), daemon=True)
        thread.start()
        return thread

    def has_active_embeddings(self) -> bool:
        with self._lock:
            return self._active_count > 0

    def _run_add(self, documents: list[str]) -> None:
        try:
            self.vector_document_service.add(documents)
        except BaseException as error:
            self.errors.append(error)
        finally:
            with self._lock:
                self._active_count -= 1


@dataclass(frozen=True)
class VectorDocumentSimilarityAdapter:
    vector_document_service: Any

    def similarity_search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        results = self.vector_document_service.search(query, top_k, None, None)
        return [
            {
                "source": result.source,
                "text": result.snippet,
                "score": result.score,
                "docId": result.doc_id,
                "chunkIndex": result.chunk_index,
            }
            for result in results
        ]
