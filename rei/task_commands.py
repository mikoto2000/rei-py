from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TextIO

from rei.commands import CommandRegistry


def register_task_commands(registry: CommandRegistry, task_service: Any) -> None:
    registry.register("task", "タスクを操作します", _TaskCommand(task_service).run)


@dataclass(frozen=True)
class _TaskCommand:
    task_service: Any

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /task SUBCOMMAND", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "auth":
            return self._auth(stdout)
        print(f"[error] unknown task command: {subcommand}", file=stderr)
        return 2

    def _auth(self, stdout: TextIO) -> int:
        self.task_service.authorize()
        print("Google Tasks の認可が完了しました", file=stdout)
        return 0
