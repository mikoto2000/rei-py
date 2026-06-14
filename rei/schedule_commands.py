from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date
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
        if subcommand == "list":
            return self._list(args[1:], stdout, stderr)
        if subcommand == "add":
            return self._add(args[1:], stdout, stderr)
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

    def _list(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _ScheduleArgumentParser(prog="/schedule list", stderr=stderr, add_help=False)
        parser.add_argument("--date", dest="target_date", type=_parse_date)
        parser.add_argument("--from", dest="from_value")
        parser.add_argument("--to", dest="to_value")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        try:
            if parsed.target_date is not None:
                events = self.google_calendar_service.list_events_for_date(parsed.target_date)
            else:
                if parsed.from_value is not None:
                    start = self.google_calendar_service.parse_datetime(parsed.from_value)
                else:
                    start = date.today().isoformat()
                    start = self.google_calendar_service.parse_datetime(start + "T00:00:00")
                end = (
                    self.google_calendar_service.parse_datetime(parsed.to_value)
                    if parsed.to_value is not None
                    else start + _one_day()
                )
                events = self.google_calendar_service.list_events(start, end)
        except RuntimeError as error:
            print(
                f"[error] {_user_facing_message(error, 'Google Calendar の予定一覧取得に失敗しました')}",
                file=stdout,
            )
            return 0
        if not events:
            print("予定はありません", file=stdout)
            return 0
        for event in events:
            print(f"{event.id} | {event.start} | {event.end} | {event.summary} | {event.location}", file=stdout)
        return 0

    def _add(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _ScheduleArgumentParser(prog="/schedule add", stderr=stderr, add_help=False)
        parser.add_argument("--start", required=True)
        parser.add_argument("--end", required=True)
        parser.add_argument("--location")
        parser.add_argument("--description")
        parser.add_argument("title_parts", nargs="+")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        try:
            start = self.google_calendar_service.parse_datetime(parsed.start)
            end = self.google_calendar_service.parse_datetime(parsed.end)
            created = self.google_calendar_service.create_event(
                " ".join(parsed.title_parts),
                start,
                end,
                parsed.location,
                parsed.description,
            )
            print(f"作成しました: {created.id} | {created.summary} | {start.isoformat()}", file=stdout)
        except RuntimeError as error:
            print(f"[error] {_user_facing_message(error, 'Google Calendar への予定追加に失敗しました')}", file=stdout)
        return 0


class _ScheduleArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO, **kwargs):
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _one_day():
    from datetime import timedelta

    return timedelta(days=1)


def _user_facing_message(error: BaseException, fallback: str) -> str:
    root = error
    while root.__cause__ is not None:
        root = root.__cause__
    message = str(root) or str(error)
    if not message:
        return fallback
    if message == fallback or message.startswith(fallback + ":"):
        return message
    return f"{fallback}: {message}"
