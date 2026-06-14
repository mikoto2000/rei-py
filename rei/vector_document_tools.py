from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class VectorDocumentTools:
    vector_document_service: Any

    def vector_document_add(self, sources: list[str]):
        return self.vector_document_service.add(sources)

    def vector_document_search(
        self,
        query: str,
        topK: int | None = None,
        threshold: float | None = None,
        source: str | None = None,
    ):
        return self.vector_document_service.search(query, topK, threshold, source)

    def vector_document_list(self):
        return self.vector_document_service.list()

    def vector_document_delete_by_doc_id(self, docId: str):
        return self.vector_document_service.delete_by_doc_id(docId)

    def vector_document_delete_by_source(self, source: str):
        return self.vector_document_service.delete_by_source(source)
