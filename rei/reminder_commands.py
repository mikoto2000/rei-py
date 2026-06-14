from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from typing import Any, TextIO

from rei.commands import CommandRegistry


def register_reminder_commands(registry: CommandRegistry, reminder_service: Any) -> None:
    registry.register("reminder", "リマインドを操作します", _ReminderCommand(reminder_service).run)


@dataclass(frozen=True)
class _ReminderCommand:
    reminder_service: Any

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /reminder SUBCOMMAND", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "add":
            return self._add(args[1:], stdout, stderr)
        if subcommand == "list":
            return self._list(stdout)
        if subcommand == "delete":
            return self._delete(args[1:], stdout, stderr)
        print(f"[error] unknown reminder command: {subcommand}", file=stderr)
        return 2

    def _add(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _ReminderArgumentParser(prog="/reminder add", stderr=stderr, add_help=False)
        parser.add_argument("--at", type=_parse_datetime)
        parser.add_argument("--target", type=_parse_datetime)
        parser.add_argument("--minutes-before", type=int)
        parser.add_argument("message_parts", nargs="+")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        message = " ".join(parsed.message_parts)
        if parsed.at is not None and parsed.target is None and parsed.minutes_before is None:
            created = self.reminder_service.add_at(message, parsed.at)
        elif parsed.at is None and parsed.target is not None and parsed.minutes_before is not None:
            created = self.reminder_service.add_before(message, parsed.target, parsed.minutes_before)
        else:
            print("[error] --at か --target と --minutes-before の組み合わせを指定してください", file=stdout)
            return 0
        print(f"追加: {created.id} | {_format_datetime(created.remind_at)} | {created.message}", file=stdout)
        return 0

    def _list(self, stdout: TextIO) -> int:
        reminders = self.reminder_service.list_active()
        if not reminders:
            print("未通知のリマインドはありません", file=stdout)
            return 0
        for reminder in reminders:
            print(
                f"{reminder.id} | {reminder.type.value} | {_format_datetime(reminder.remind_at)} | {reminder.message}",
                file=stdout,
            )
        return 0

    def _delete(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _ReminderArgumentParser(prog="/reminder delete", stderr=stderr, add_help=False)
        parser.add_argument("id", type=int)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        self.reminder_service.delete(parsed.id)
        print(f"削除: {parsed.id}", file=stdout)
        return 0


class _ReminderArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO, **kwargs):
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _format_datetime(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")
