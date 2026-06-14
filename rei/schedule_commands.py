from __future__ import annotations

from dataclasses import dataclass
from typing import Any, TextIO

from rei.commands import CommandRegistry


def register_schedule_commands(registry: CommandRegistry, google_calendar_service: Any) -> None:
    registry.register("schedule", "Google Calendar の予定を操作します", _ScheduleCommand(google_calendar_service).run)


@dataclass(frozen=True)
class _ScheduleCommand:
    google_calendar_service: Any

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /schedule SUBCOMMAND", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "auth":
            return self._auth(stdout)
        if subcommand == "refresh-token":
            return self._refresh_token(stdout)
        print(f"[error] unknown schedule command: {subcommand}", file=stderr)
        return 2

    def _auth(self, stdout: TextIO) -> int:
        self.google_calendar_service.authorize()
        print("Google Calendar の認可が完了しました", file=stdout)
        return 0

    def _refresh_token(self, stdout: TextIO) -> int:
        self.google_calendar_service.refresh_token()
        print("Google Calendar のトークンを更新しました", file=stdout)
        return 0
