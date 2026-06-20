from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Any, TextIO

from rei.commands import CommandRegistry


def register_bsky_commands(registry: CommandRegistry, bluesky_post_service: Any, conversation_repository: Any) -> None:
    registry.register("bsky", "Bluesky 投稿コマンド", _BskyCommand(bluesky_post_service, conversation_repository).run)


@dataclass(frozen=True)
class _BskyCommand:
    bluesky_post_service: Any
    conversation_repository: Any

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /bsky {reply|history-users|history}", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "reply":
            return self._reply(args[1:], stdout, stderr)
        if subcommand == "history-users":
            return self._history_users(stdout)
        if subcommand == "history":
            return self._history(args[1:], stdout, stderr)
        print(f"unknown bsky command: {subcommand}", file=stderr)
        return 2

    def _reply(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /bsky reply TARGET_POST [TEXT...]", file=stderr)
            return 2
        target_post = args[0]
        text = None if len(args) == 1 else " ".join(args[1:])
        result = self.bluesky_post_service.reply(target_post, text)
        print(result.message, file=stdout)
        if result.success:
            print(f"postUri: {result.post_uri}", file=stdout)
            if result.post_url is not None:
                print(f"postUrl: {result.post_url}", file=stdout)
        return 0

    def _history_users(self, stdout: TextIO) -> int:
        handles = self.conversation_repository.list_handles()
        if not handles:
            print("会話履歴のあるユーザーはありません", file=stdout)
            return 0
        for handle in handles:
            print(handle, file=stdout)
        return 0

    def _history(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _BskyArgumentParser(prog="/bsky history", stderr=stderr, add_help=False)
        parser.add_argument("--limit", type=int, default=20)
        parser.add_argument("handle")
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)
        messages = self.conversation_repository.find_recent(parsed.handle, parsed.limit)
        if not messages:
            print(f"対象ユーザーの会話履歴はありません: {parsed.handle}", file=stdout)
            return 0
        for message in messages:
            print(f"{message.created_at} | {message.role} | {message.content}", file=stdout)
        return 0


class _BskyArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO, **kwargs):
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)
