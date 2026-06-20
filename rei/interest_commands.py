from __future__ import annotations

import argparse
from dataclasses import dataclass
from typing import Any, TextIO

from rei.commands import CommandRegistry


def register_interest_commands(registry: CommandRegistry, interest_update_service: Any, interest_discovery_job: Any) -> None:
    registry.register(
        "interest",
        "興味更新を確認します",
        _InterestCommand(interest_update_service, interest_discovery_job).run,
    )


@dataclass(frozen=True)
class _InterestCommand:
    interest_update_service: Any
    interest_discovery_job: Any

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /interest {list|discover}", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "list":
            return self._list(args[1:], stdout, stderr)
        if subcommand == "discover":
            return self._discover(stdout)
        print(f"unknown interest command: {subcommand}", file=stderr)
        return 2

    def _list(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        parser = _InterestArgumentParser(prog="/interest list", stderr=stderr, add_help=False)
        parser.add_argument("--hours", type=int, default=24)
        try:
            parsed = parser.parse_args(args)
        except SystemExit as error:
            return int(error.code)

        updates = self.interest_update_service.list_recent(parsed.hours)
        if not updates:
            print("興味更新はありません", file=stdout)
            return 0

        for update in updates:
            urls = "" if not update.source_urls else ", ".join(update.source_urls)
            print(
                f"{update.id} | {update.created_at} | {update.topic} | {update.summary} | {urls}",
                file=stdout,
            )
        return 0

    def _discover(self, stdout: TextIO) -> int:
        saved_updates = self.interest_discovery_job.discover_now(lambda message: print(message, file=stdout))
        print(f"興味更新を {len(saved_updates)} 件追加しました", file=stdout)
        for update in saved_updates:
            print(f"- {update.topic} | {update.summary}", file=stdout)
        return 0


class _InterestArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO, **kwargs):
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)
