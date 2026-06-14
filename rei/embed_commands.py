from __future__ import annotations

import argparse
from collections import defaultdict
from dataclasses import dataclass
from typing import Any, TextIO

from rei.commands import CommandRegistry


def register_embed_commands(registry: CommandRegistry, vector_document_service: Any) -> None:
    registry.register("embed", "文書をベクトルストアに登録・検索します", _EmbedCommand(vector_document_service).run)


@dataclass(frozen=True)
class _EmbedCommand:
    vector_document_service: Any

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /embed SUBCOMMAND", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "add":
            return self._add(args[1:], stdout, stderr)
        if subcommand == "search":
            return self._search(args[1:], stdout, stderr)
        if subcommand == "list":
            return self._list(stdout)
        if subcommand == "delete":
            return self._delete(args[1:], stdout, stderr)
        print(f"[error] unknown embed command: {subcommand}", file=stderr)
        return 2

    def _add(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _EmbedArgumentParser(prog="/embed add", stderr=stderr, add_help=False)
        parser.add_argument("documents", nargs="+")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        for entry in self.vector_document_service.add(parsed.documents):
            print(f"追加: {entry.doc_id} | {entry.source} | chunks={entry.chunk_count}", file=stdout)
        return 0

    def _search(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _EmbedArgumentParser(prog="/embed search", stderr=stderr, add_help=False)
        parser.add_argument("--top-k", type=int, default=5)
        parser.add_argument("--threshold", type=float)
        parser.add_argument("--source")
        parser.add_argument("query", nargs="+")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        results = self.vector_document_service.search(
            " ".join(parsed.query),
            parsed.top_k,
            parsed.threshold,
            parsed.source,
        )
        if not results:
            print("検索結果はありません", file=stdout)
            return 0
        for result in results:
            print(
                f"{result.source} | docId={result.doc_id} | chunk={result.chunk_index} | score={result.score:.3f} | {result.snippet}",
                file=stdout,
            )
        return 0

    def _list(self, stdout: TextIO) -> int:
        entries = self.vector_document_service.list()
        if not entries:
            print("登録済み文書はありません", file=stdout)
            return 0
        grouped = defaultdict(list)
        for entry in entries:
            grouped[entry.source].append(entry)
        for source in sorted(grouped):
            group = grouped[source]
            docs = len(group)
            chunks = sum(entry.chunk_count for entry in group)
            latest = max(entry.ingested_at for entry in group)
            print(f"{source} | docs={docs} | chunks={chunks} | latest={latest}", file=stdout)
        return 0

    def _delete(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _EmbedArgumentParser(prog="/embed delete", stderr=stderr, add_help=False)
        parser.add_argument("--doc-id")
        parser.add_argument("--source")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        if bool(parsed.doc_id) == bool(parsed.source):
            print("[error] --doc-id または --source のどちらか一方を指定してください", file=stderr)
            return 2
        if parsed.doc_id:
            deleted = self.vector_document_service.delete_by_doc_id(parsed.doc_id)
            print(f"削除: {parsed.doc_id}" if deleted else f"対象なし: {parsed.doc_id}", file=stdout)
            return 0
        deleted_count = self.vector_document_service.delete_by_source(parsed.source)
        print(f"削除: {parsed.source} | docs={deleted_count}", file=stdout)
        return 0


class _EmbedArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO, **kwargs):
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)
