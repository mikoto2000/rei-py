from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import datetime
from typing import Any, TextIO

from rei.commands import CommandRegistry


def register_feed_commands(registry: CommandRegistry, feed_service: Any, feed_update_service: Any | None = None, feed_summary_service: Any | None = None) -> None:
    registry.register("feed", "RSS/Atom フィードを操作します", _FeedCommand(feed_service, feed_update_service, feed_summary_service).run)


@dataclass(frozen=True)
class _FeedCommand:
    feed_service: Any
    feed_update_service: Any | None = None
    feed_summary_service: Any | None = None

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /feed SUBCOMMAND", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "add":
            return self._add(args[1:], stdout, stderr)
        if subcommand == "list":
            return self._list(stdout)
        if subcommand == "edit":
            return self._edit(args[1:], stdout, stderr)
        if subcommand == "delete":
            return self._delete(args[1:], stdout, stderr)
        if subcommand == "update":
            return self._update(args[1:], stdout, stderr)
        if subcommand == "summary":
            return self._summary(stdout, stderr)
        if subcommand == "item":
            return self._item(args[1:], stdout, stderr)
        print(f"[error] unknown feed command: {subcommand}", file=stderr)
        return 2

    def _add(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _FeedArgumentParser(prog="/feed add", stderr=stderr, add_help=False)
        parser.add_argument("--name")
        parser.add_argument("url")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        created = self.feed_service.add(parsed.url, parsed.name)
        print(f"追加: {created.id} | {_display_name(created.display_name)} | {created.url}", file=stdout)
        return 0

    def _list(self, stdout: TextIO) -> int:
        feeds = self.feed_service.list()
        if not feeds:
            print("登録済みフィードはありません", file=stdout)
            return 0
        for feed in feeds:
            last_fetched_at = "-" if feed.last_fetched_at is None else feed.last_fetched_at.isoformat()
            status = "enabled" if feed.enabled else "disabled"
            print(f"{_display_name(feed.display_name)} | {feed.url} | {last_fetched_at} | {status}", file=stdout)
        return 0

    def _edit(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _FeedArgumentParser(prog="/feed edit", stderr=stderr, add_help=False)
        parser.add_argument("--name")
        parser.add_argument("--enabled", action="store_true")
        parser.add_argument("--disabled", action="store_true")
        parser.add_argument("id", type=int)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        enabled = None if parsed.enabled == parsed.disabled else parsed.enabled
        updated = self.feed_service.update(parsed.id, parsed.name, enabled)
        status = "enabled" if updated.enabled else "disabled"
        print(f"更新: {updated.id} | {_display_name(updated.display_name)} | {status}", file=stdout)
        return 0

    def _delete(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _FeedArgumentParser(prog="/feed delete", stderr=stderr, add_help=False)
        parser.add_argument("id", type=int)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        self.feed_service.delete(parsed.id)
        print(f"削除: {parsed.id}", file=stdout)
        return 0

    def _update(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if self.feed_update_service is None:
            print("[error] feed update service is not configured", file=stderr)
            return 1
        parser = _FeedArgumentParser(prog="/feed update", stderr=stderr, add_help=False)
        parser.add_argument("id", nargs="?", type=int)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        results = self.feed_update_service.update_all() if parsed.id is None else [self.feed_update_service.update(parsed.id)]
        for result in results:
            _print_update_result(result, stdout)
        return 0

    def _summary(self, stdout: TextIO, stderr: TextIO) -> int:
        if self.feed_summary_service is None:
            print("[error] feed summary service is not configured", file=stderr)
            return 1
        print(self.feed_summary_service.summarize_briefing(), file=stdout)
        return 0

    def _item(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /feed item SUBCOMMAND", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "list":
            return self._item_list(args[1:], stdout, stderr)
        if subcommand == "summarize":
            return self._item_summarize(args[1:], stdout, stderr)
        print(f"[error] unknown feed item command: {subcommand}", file=stderr)
        return 2

    def _item_list(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _FeedArgumentParser(prog="/feed item list", stderr=stderr, add_help=False)
        parser.add_argument("--from", dest="from_value", type=_parse_datetime)
        parser.add_argument("--to", dest="to_value", type=_parse_datetime)
        parser.add_argument("--limit", type=int, default=10)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        from_ = parsed.from_value or _parse_datetime("1970-01-01T00:00:00Z")
        to = parsed.to_value or datetime.now().astimezone()
        items = self.feed_service.list_briefing_items(from_, to, parsed.limit)
        if not items:
            print("対象期間の記事はありません", file=stdout)
            return 0
        for item in items:
            print(
                f"{item.id} | {_format_datetime(item.published_at)} | {item.feed_name} | {item.title} | {item.url}",
                file=stdout,
            )
        return 0

    def _item_summarize(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if self.feed_summary_service is None:
            print("[error] feed summary service is not configured", file=stderr)
            return 1
        parser = _FeedArgumentParser(prog="/feed item summarize", stderr=stderr, add_help=False)
        parser.add_argument("item_id", type=int)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        print(self.feed_summary_service.summarize_item(parsed.item_id), file=stdout)
        return 0


class _FeedArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO, **kwargs):
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)


def _display_name(value: str | None) -> str:
    return "-" if value is None or not value.strip() else value


def _print_update_result(result, stdout: TextIO) -> None:
    if result.error_message is None or not result.error_message.strip():
        print(f"更新: {result.feed_name} | +{result.added_items}", file=stdout)
    else:
        print(f"更新失敗: {result.feed_name} | {result.error_message}", file=stdout)


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _format_datetime(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")
