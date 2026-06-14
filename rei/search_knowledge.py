from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from rei.web_search import WebSearchContext


@dataclass(frozen=True)
class SearchKnowledgeResult:
    query: str
    vector_results: list[Any]
    web_context: WebSearchContext
    web_search_skipped_message: str | None = None


@dataclass(frozen=True)
class SearchKnowledgeService:
    vector_document_service: Any
    web_search_orchestrator: Any

    def search(
        self,
        query: str,
        vector_top_k: int | None,
        web_top_k: int | None,
        threshold: float | None,
        source: str | None,
    ) -> SearchKnowledgeResult:
        vector_results = self.vector_document_service.search(query, vector_top_k, threshold, source)
        try:
            return SearchKnowledgeResult(
                query=query,
                vector_results=vector_results,
                web_context=self.web_search_orchestrator.search(query, web_top_k),
            )
        except RuntimeError as error:
            return SearchKnowledgeResult(
                query=query,
                vector_results=vector_results,
                web_context=WebSearchContext.primary_only([]),
                web_search_skipped_message=str(error),
            )


@dataclass(frozen=True)
class SearchKnowledgeTools:
    search_knowledge_service: SearchKnowledgeService

    def search_knowledge(
        self,
        query: str,
        vectorTopK: int | None = None,
        webTopK: int | None = None,
        threshold: float | None = None,
        source: str | None = None,
    ) -> str:
        result = self.search_knowledge_service.search(query, vectorTopK, webTopK, threshold, source)
        return format_search_knowledge_result(result)


def format_search_knowledge_result(result: SearchKnowledgeResult) -> str:
    return (
        f"質問:\n{result.query}\n\n"
        f"ベクトルストア検索結果:\n{_format_vector_results(result.vector_results)}\n\n"
        f"Web 一次情報:\n{_format_web_results(result.web_context.primary_results)}\n\n"
        f"Web 補足情報:\n{_format_web_results(result.web_context.secondary_results)}"
    )


def _format_vector_results(results: list[Any]) -> str:
    if not results:
        return "該当なし"
    lines = []
    for result in results:
        lines.append(
            "- source="
            f"{getattr(result, 'source', '')}"
            f" | docId={getattr(result, 'doc_id', '')}"
            f" | chunk={getattr(result, 'chunk_index', '')}"
            f" | score={float(getattr(result, 'score', 0.0)):.3f}"
            f" | snippet={getattr(result, 'snippet', '')}"
        )
    return "\n".join(lines)


def _format_web_results(results: list[Any]) -> str:
    if not results:
        return "該当なし"
    lines = []
    for result in results:
        lines.append(
            "- title="
            f"{getattr(result, 'title', '')}"
            f" | url={getattr(result, 'url', '')}"
            f" | publishedAt={getattr(result, 'published_at', None)}"
            f" | content={getattr(result, 'content', '')}"
        )
    return "\n".join(lines)
