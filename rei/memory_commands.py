from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TextIO

from rei.commands import CommandRegistry


def register_memory_commands(registry: CommandRegistry, memory_service: Any) -> None:
    registry.register("memory", "記憶管理コマンド", _MemoryCommand(memory_service).run)


@dataclass(frozen=True)
class _MemoryCommand:
    memory_service: Any

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /memory SUBCOMMAND", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "list":
            return self._list(stdout)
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


def _content_preview(content: str | None) -> str:
    if content is None:
        return ""
    return content if len(content) <= 100 else content[:100] + "…"
