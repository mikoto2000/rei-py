from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any, TextIO

from rei.commands import CommandRegistry
from rei.memory_models import MemoryStatus


def register_memory_commands(registry: CommandRegistry, memory_service: Any, memory_exporter: Any | None = None) -> None:
    registry.register("memory", "記憶管理コマンド", _MemoryCommand(memory_service, memory_exporter).run)


@dataclass(frozen=True)
class _MemoryCommand:
    memory_service: Any
    memory_exporter: Any | None = None

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /memory SUBCOMMAND", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "list":
            return self._list(stdout)
        if subcommand == "search":
            return self._search(args[1:], stdout)
        if subcommand == "forget":
            return self._forget(args[1:], stdout)
        if subcommand == "export":
            return self._export(args[1:], stdout, stderr)
        print(f"[error] unknown memory command: {subcommand}", file=stderr)
        return 2

    def _list(self, stdout: TextIO) -> int:
        memories = self.memory_service.list_active_with_expiry_check()
        if not memories:
            print("保存済みの記憶はありません", file=stdout)
            return 0
        for memory in memories:
            print(f"{memory.id} | {memory.type.value} | {_content_preview(memory.content)}", file=stdout)
        return 0

    def _search(self, args: list[str], stdout: TextIO) -> int:
        limit = 10
        query_parts: list[str] = []
        index = 0
        while index < len(args):
            if args[index] == "--limit" and index + 1 < len(args):
                limit = int(args[index + 1])
                index += 2
                continue
            query_parts.append(args[index])
            index += 1
        query = " ".join(query_parts)
        if not query.strip():
            print("検索クエリを入力してください", file=stdout)
            return 0
        if len(query) > 200:
            print("検索クエリは 200 文字以内で入力してください", file=stdout)
            return 0
        memories = self.memory_service.search(query, limit)
        if not memories:
            print("該当する記憶が見つかりませんでした", file=stdout)
            return 0
        for memory in memories:
            print(f"{memory.id} | {memory.type.value} | {memory.content}", file=stdout)
        return 0

    def _forget(self, args: list[str], stdout: TextIO) -> int:
        memory_id = args[0] if args else ""
        if not memory_id.strip():
            print("有効な記憶 ID を入力してください", file=stdout)
            return 0
        existing = self.memory_service.find_by_id(memory_id)
        if existing is None:
            print("指定された ID の記憶が見つかりません", file=stdout)
            return 0
        if existing.status == MemoryStatus.DELETED:
            print("指定された記憶はすでに削除済みです", file=stdout)
            return 0
        self.memory_service.update_status(memory_id, MemoryStatus.DELETED)
        print(f"記憶 {memory_id} を削除しました", file=stdout)
        return 0

    def _export(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if self.memory_exporter is None:
            print("[error] memory exporter is not configured", file=stderr)
            return 1
        export_dir = Path(".rei/memory-export")
        index = 0
        while index < len(args):
            if args[index] == "--dir" and index + 1 < len(args):
                export_dir = Path(args[index + 1])
                index += 2
                continue
            index += 1
        result = self.memory_exporter.export(export_dir)
        if result.count == 0:
            print("エクスポート対象の記憶がありません", file=stdout)
            return 0
        print(f"エクスポート完了: {result.latest_md}", file=stdout)
        print(f"件数: {result.count}", file=stdout)
        return 0


def _content_preview(content: str | None) -> str:
    if content is None:
        return ""
    return content if len(content) <= 100 else content[:100] + "…"
