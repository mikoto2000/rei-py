from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, TextIO

from rei.commands import CommandRegistry


def register_briefing_commands(registry: CommandRegistry, briefing_service: Any) -> None:
    registry.register("briefing", "日次ブリーフィングを表示します", _BriefingCommand(briefing_service).run)


@dataclass(frozen=True)
class _BriefingCommand:
    briefing_service: Any

    def run(self, args: list[str], stdout: TextIO, stderr: TextIO) -> int:
        if not args:
            print("usage: /briefing SUBCOMMAND", file=stderr)
            return 2
        subcommand = args[0]
        if subcommand == "today":
            return self._today(stdout, stderr)
        print(f"[error] unknown briefing command: {subcommand}", file=stderr)
        return 2

    def _today(self, stdout: TextIO, stderr: TextIO) -> int:
        try:
            _print_briefing(self.briefing_service.today(), stdout)
            return 0
        except Exception as error:
            print(f"[error] 日次ブリーフィングの生成に失敗しました: {error}", file=stderr)
            return 1


def _print_briefing(briefing, stdout: TextIO) -> None:
    print(f"日次ブリーフィング | {briefing.date}", file=stdout)
    print(f"概要: {briefing.overview}", file=stdout)

    print("予定:", file=stdout)
    if not briefing.events:
        print("- 予定はありません", file=stdout)
    else:
        for event in briefing.events:
            print(f"- {event.start} | {event.summary} | {event.location}", file=stdout)

    print("未完了タスク:", file=stdout)
    if not briefing.open_tasks:
        print("- 未完了タスクはありません", file=stdout)
    else:
        for task in briefing.open_tasks:
            print(f"- {task.id} | {task.due_date or ''} | {task.title}", file=stdout)

    print("関連文書:", file=stdout)
    if not briefing.related_documents:
        print("- 関連文書はありません", file=stdout)
    else:
        for document in briefing.related_documents:
            print(f"- {document}", file=stdout)

    print("リマインダー:", file=stdout)
    reminders = getattr(briefing, "reminders", [])
    if not reminders:
        print("- リマインダーはありません", file=stdout)
    else:
        for reminder in reminders:
            print(f"- {reminder.id} | {_format_datetime(reminder.remind_at)} | {reminder.message}", file=stdout)

    print("新着記事:", file=stdout)
    if not briefing.feed_items:
        print("- 昨日 00:00 以降の新着記事はありませんでした", file=stdout)
    else:
        for item in briefing.feed_items:
            print(
                f"- {_format_datetime(item.published_at)} | {item.feed_name} | {item.title} | {item.url}",
                file=stdout,
            )

    print("気になりそうな話題:", file=stdout)
    if not briefing.interest_updates:
        print("- 該当なし", file=stdout)
    else:
        for update in briefing.interest_updates:
            print(f"- {update}", file=stdout)

    print("注意点:", file=stdout)
    for caution_point in briefing.caution_points:
        print(f"- {caution_point}", file=stdout)

    print("次アクション:", file=stdout)
    for next_action in briefing.next_actions:
        print(f"- {next_action}", file=stdout)


def _format_datetime(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")
