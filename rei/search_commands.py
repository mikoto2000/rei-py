from __future__ import annotations

import argparse
import inspect
from dataclasses import dataclass
from typing import Any, TextIO

from rei.commands import CommandRegistry
from rei.search_knowledge import SearchKnowledgeResult, format_search_knowledge_result


def register_search_commands(registry: CommandRegistry, web_search_orchestrator: Any) -> None:
    registry.register("search", "Web 検索結果を表示します", _SearchCommand(web_search_orchestrator).run)


@dataclass(frozen=True)
class _SearchCommand:
    web_search_orchestrator: Any

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _SearchArgumentParser(prog="/search", stderr=stderr, add_help=False)
        parser.add_argument("--vector-top-k", type=int, default=3)
        parser.add_argument("--web-top-k", type=int, default=5)
        parser.add_argument("--threshold", type=float)
        parser.add_argument("--source")
        parser.add_argument("query", nargs="+")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        query = " ".join(parsed.query)
        try:
            result = _run_search(
                self.web_search_orchestrator,
                query,
                parsed.vector_top_k,
                parsed.web_top_k,
                parsed.threshold,
                parsed.source,
            )
        except KeyboardInterrupt:
            print("[cancelled]", file=stderr)
            return 0
        except Exception as error:
            print(f"[error] 検索結果の取得に失敗しました: {error}", file=stderr)
            return 1
        if isinstance(result, SearchKnowledgeResult):
            _print_search_knowledge_result(result, stdout)
        else:
            _print_web_results(result, stdout)
        return 0


class _SearchArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO, **kwargs):
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)


def _print_web_results(context, stdout: TextIO) -> None:
    print("Web 一次情報:", file=stdout)
    _print_page_list(context.primary_results, stdout)
    print("Web 補足情報:", file=stdout)
    _print_page_list(context.secondary_results, stdout)
    sources = [page.url for page in context.all_results()]
    if sources:
        print("=== sources ===", file=stdout)
        for source in dict.fromkeys(sources):
            print(f"- {source}", file=stdout)


def _print_page_list(pages, stdout: TextIO) -> None:
    if not pages:
        print("該当なし", file=stdout)
        return
    for page in pages:
        print(
            f"- title={page.title} | url={page.url} | publishedAt={page.published_at} | snippet={page.snippet} | content={page.content}",
            file=stdout,
        )


def _run_search(search_service, query: str, vector_top_k: int, web_top_k: int, threshold: float | None, source: str | None):
    parameters = inspect.signature(search_service.search).parameters
    if len(parameters) >= 5:
        return search_service.search(query, vector_top_k, web_top_k, threshold, source)
    return search_service.search(query, web_top_k)


def _print_search_knowledge_result(result: SearchKnowledgeResult, stdout: TextIO) -> None:
    if result.web_search_skipped_message:
        print(f"[web search skipped] {result.web_search_skipped_message}", file=stdout)
    print(format_search_knowledge_result(result), file=stdout)
    sources = [item.source for item in result.vector_results]
    sources.extend(page.url for page in result.web_context.all_results())
    if sources:
        print("=== sources ===", file=stdout)
        for source in dict.fromkeys(sources):
            print(f"- {source}", file=stdout)
