from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import date
from typing import Any, TextIO

from rei.commands import CommandRegistry
from rei.task_models import TaskQuery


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
        if subcommand == "add":
            return self._add(args[1:], stdout, stderr)
        if subcommand == "list":
            return self._list(args[1:], stdout, stderr)
        if subcommand == "done":
            return self._done(args[1:], stdout, stderr)
        if subcommand == "delete":
            return self._delete(args[1:], stdout, stderr)
        print(f"[error] unknown task command: {subcommand}", file=stderr)
        return 2

    def _auth(self, stdout: TextIO) -> int:
        self.task_service.authorize()
        print("Google Tasks の認可が完了しました", file=stdout)
        return 0

    def _add(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _TaskArgumentParser(prog="/task add", stderr=stderr, add_help=False)
        parser.add_argument("--due", dest="due_date", type=_parse_date)
        parser.add_argument("--priority", type=int, default=3)
        parser.add_argument("--tag", action="append", default=[])
        parser.add_argument("title_parts", nargs="+")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        tags = _parse_tags(parsed.tag)
        try:
            created = self.task_service.add(" ".join(parsed.title_parts), parsed.due_date, parsed.priority, tags)
            print(f"追加: {created.id} | {created.title}", file=stdout)
        except RuntimeError as error:
            print(f"[error] {_user_facing_message(error, 'Google Tasks へのタスク追加に失敗しました')}", file=stdout)
        return 0

    def _list(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _TaskArgumentParser(prog="/task list", stderr=stderr, add_help=False)
        parser.add_argument("--priority", type=int)
        parser.add_argument("--tag")
        parser.add_argument("--due-before", dest="due_before", type=_parse_date)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        try:
            tasks = self.task_service.list_open(TaskQuery(parsed.priority, parsed.tag, parsed.due_before))
        except RuntimeError as error:
            print(f"[error] {_user_facing_message(error, 'Google Tasks の一覧取得に失敗しました')}", file=stdout)
            return 0
        if not tasks:
            print("未完了タスクはありません", file=stdout)
            return 0
        for task in tasks:
            due_date = "" if task.due_date is None else task.due_date.isoformat()
            tags = ",".join(task.tags)
            print(f"{task.id} | {task.priority} | {due_date} | {task.title} | {tags}", file=stdout)
        return 0

    def _done(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _TaskArgumentParser(prog="/task done", stderr=stderr, add_help=False)
        parser.add_argument("id", type=int)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        try:
            completed = self.task_service.complete(parsed.id)
            print(f"完了: {completed.id} | {completed.title}", file=stdout)
        except RuntimeError as error:
            print(f"[error] {_user_facing_message(error, 'Google Tasks の完了更新に失敗しました')}", file=stdout)
        return 0

    def _delete(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _TaskArgumentParser(prog="/task delete", stderr=stderr, add_help=False)
        parser.add_argument("id", type=int)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        try:
            self.task_service.delete(parsed.id)
            print(f"削除: {parsed.id}", file=stdout)
        except RuntimeError as error:
            print(f"[error] {_user_facing_message(error, 'Google Tasks の削除に失敗しました')}", file=stdout)
        return 0


class _TaskArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO, **kwargs):
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)


def _parse_date(value: str) -> date:
    return date.fromisoformat(value)


def _parse_tags(values: list[str]) -> list[str]:
    tags: list[str] = []
    for value in values:
        tags.extend(tag for tag in value.split(",") if tag)
    return tags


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
