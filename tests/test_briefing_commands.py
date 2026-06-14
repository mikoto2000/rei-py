from __future__ import annotations

import io
import unittest
from datetime import date, datetime, timezone

from rei.briefing_commands import register_briefing_commands
from rei.briefing_models import DailyBriefing
from rei.commands import CommandRegistry
from rei.feed_models import FeedBriefingItem
from rei.google_calendar import GoogleCalendarEventSummary
from rei.reminder_models import Reminder, ReminderType
from rei.task_models import Task, TaskStatus


class FakeBriefingService:
    def __init__(self, briefing):
        self.briefing = briefing
        self.today_calls = 0

    def today(self):
        self.today_calls += 1
        return self.briefing


class BriefingCommandTest(unittest.TestCase):
    def test_today_command_prints_daily_briefing(self):
        service = FakeBriefingService(
            DailyBriefing(
                date=date(2026, 3, 27),
                events=[
                    GoogleCalendarEventSummary(
                        id="evt-1",
                        summary="顧客定例",
                        start="2026-03-27T09:00:00+09:00",
                        end="2026-03-27T10:00:00+09:00",
                        location="会議室A",
                        status="confirmed",
                    )
                ],
                open_tasks=[
                    Task(
                        id=1,
                        title="提案書更新",
                        due_date=date(2026, 3, 27),
                        priority=1,
                        status=TaskStatus.OPEN,
                        tags=["sales"],
                        created_at=None,
                        completed_at=None,
                    )
                ],
                overdue_tasks=[],
                related_documents=["docs/proposal.md | 顧客向け提案資料の要点"],
                feed_items=[
                    FeedBriefingItem(
                        id=1,
                        title="Spring AI 2.0 M3",
                        url="https://example.com/spring-ai",
                        published_at=datetime(2026, 3, 27, 5, 0, 0, tzinfo=timezone.utc),
                        feed_name="Example Feed",
                    )
                ],
                interest_updates=["Neovim 開発環境 | Neovim docs | https://example.com/nvim"],
                overview="午前は顧客定例、午後は提案書更新のフォローが中心です。",
                caution_points=["会議前に提案資料を確認してください。"],
                next_actions=["顧客定例の前に論点を3つに絞る。"],
                reminders=[
                    Reminder(
                        id=10,
                        message="定例会議の準備",
                        type=ReminderType.AT_TIME,
                        remind_at=datetime(2026, 3, 27, 8, 30, 0, tzinfo=timezone.utc),
                        target_at=None,
                        minutes_before=None,
                        notified=False,
                        created_at=datetime(2026, 3, 26, 9, 0, 0, tzinfo=timezone.utc),
                        notified_at=None,
                    )
                ],
            )
        )
        registry = CommandRegistry()
        register_briefing_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/briefing today", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual(1, service.today_calls)
        output = stdout.getvalue()
        self.assertIn("日次ブリーフィング | 2026-03-27", output)
        self.assertIn("顧客定例", output)
        self.assertIn("提案書更新", output)
        self.assertIn("docs/proposal.md", output)
        self.assertIn("Spring AI 2.0 M3", output)
        self.assertIn("定例会議の準備", output)
        self.assertIn("Neovim 開発環境", output)
        self.assertIn("会議前に提案資料を確認してください。", output)

    def test_briefing_command_rejects_unknown_subcommand(self):
        registry = CommandRegistry()
        register_briefing_commands(registry, FakeBriefingService(None))
        stderr = io.StringIO()

        exit_code = registry.dispatch("/briefing yesterday", stdout=io.StringIO(), stderr=stderr)

        self.assertEqual(2, exit_code)
        self.assertIn("unknown briefing command", stderr.getvalue())


if __name__ == "__main__":
    unittest.main()
