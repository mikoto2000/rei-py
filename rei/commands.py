from __future__ import annotations

import shlex
import sys
from collections.abc import Callable
from dataclasses import dataclass
from typing import TextIO


CommandHandler = Callable[[list[str], TextIO, TextIO], int | None]


@dataclass(frozen=True)
class RegisteredCommand:
    name: str
    description: str
    handler: CommandHandler


class CommandRegistry:
    def __init__(self) -> None:
        self._commands: dict[str, RegisteredCommand] = {}

    def register(self, name: str, description: str, handler: CommandHandler) -> None:
        normalized = name.strip().lstrip("/")
        if not normalized:
            raise ValueError("command name must not be blank")
        self._commands[normalized] = RegisteredCommand(normalized, description, handler)

    def dispatch(
        self,
        command_line: str,
        *,
        stdout: TextIO = sys.stdout,
        stderr: TextIO = sys.stderr,
    ) -> int:
        parts = shlex.split(command_line.strip().lstrip("/"))
        if not parts:
            return 0

        command = self._commands.get(parts[0])
        if command is None:
            print(f"[error] unknown command: /{parts[0]}", file=stderr)
            return 2

        result = command.handler(parts[1:], stdout, stderr)
        return 0 if result is None else result

    def format_help(self) -> str:
        lines = ["Commands:"]
        for command in sorted(self._commands.values(), key=lambda item: item.name):
            lines.append(f"/{command.name}  {command.description}")
        return "\n".join(lines)
