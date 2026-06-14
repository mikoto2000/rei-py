from __future__ import annotations

import unittest
from dataclasses import dataclass
from datetime import date, datetime, timezone

from rei.briefing_models import BriefingContext, BriefingNarration
from rei.briefing_service import BriefingService
from rei.feed_models import FeedBriefingItem, FeedProperties
from rei.google_calendar import GoogleCalendarEventSummary
from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType
from rei.reminder_models import Reminder, ReminderType
from rei.task_models import Task, TaskStatus


class FakeCalendarService:
    def __init__(self, events):
        self.events = events
        self.list_events_for_date_calls = []

    def list_events_for_date(self, target_date):
        self.list_events_for_date_calls.append(target_date)
        return list(self.events)


class FakeTaskService:
    def __init__(self, tasks):
        self.tasks = tasks

    def list_open(self):
        return list(self.tasks)


class FakeVectorStore:
    def __init__(self, documents):
        self.documents = documents
        self.queries = []

    def similarity_search(self, query, top_k=3):
        self.queries.append((query, top_k))
        return list(self.documents)


class FakeNarrator:
    def __init__(self, narration):
        self.narration = narration
        self.contexts: list[BriefingContext] = []

    def narrate(self, context):
        self.contexts.append(context)
        return self.narration


class FakeFeedService:
    def __init__(self, items):
        self.items = items
        self.calls = []

    def list_briefing_items(self, from_, to, limit):
        self.calls.append((from_, to, limit))
        return list(self.items)


@dataclass(frozen=True)
class FakeInterestUpdate:
    topic: str
    summary: str
    source_urls: list[str]


class FakeInterestUpdateService:
    def __init__(self, updates):
        self.updates = updates
        self.calls = []

    def list_recent(self, hours):
        self.calls.append(hours)
        return list(self.updates)


class FakeReminderService:
    def __init__(self, reminders):
        self.reminders = reminders

    def list_active(self):
        return list(self.reminders)


class FakeMemoryService:
    def __init__(self, memories):
        self.memories = memories
        self.searches = []

    def search(self, query, limit):
        self.searches.append((query, limit))
        return list(self.memories)


class BriefingServiceTest(unittest.TestCase):
    def test_briefing_for_aggregates_events_tasks_documents_feed_interest_reminders_and_memory(self):
        target_date = date(2026, 3, 27)
        event = GoogleCalendarEventSummary(
            id="evt-1",
            summary="顧客定例",
            start="2026-03-27T09:00:00+09:00",
            end="2026-03-27T10:00:00+09:00",
            location="会議室A",
            status="confirmed",
        )
        overdue_task = _task(1, "提案書更新", date(2026, 3, 26))
        today_task = _task(2, "議事メモ整理", date(2026, 3, 27))
        feed_item = FeedBriefingItem(
            id=1,
            title="Spring AI 2.0 M3",
            url="https://example.com/spring-ai",
            published_at=datetime(2026, 3, 27, 5, 0, 0, tzinfo=timezone.utc),
            feed_name="Example Feed",
        )
        reminder = Reminder(
            id=10,
            message="定例会議の準備",
            type=ReminderType.AT_TIME,
            remind_at=datetime(2026, 3, 27, 8, 30, tzinfo=timezone.utc),
            target_at=None,
            minutes_before=None,
            notified=False,
            created_at=datetime(2026, 3, 26, 9, 0, tzinfo=timezone.utc),
            notified_at=None,
        )
        memory = Memory(
            id="mem-1",
            content="顧客定例では価格改定の説明を優先する",
            type=MemoryType.KNOWLEDGE,
            scope=MemoryScope.PROJECT,
            status=MemoryStatus.ACTIVE,
            confidence=0.9,
            expires_at=None,
            created_at=datetime(2026, 3, 20, tzinfo=timezone.utc),
            updated_at=datetime(2026, 3, 20, tzinfo=timezone.utc),
        )
        narrator = FakeNarrator(
            BriefingNarration(
                overview="午前は顧客定例、午後は提案書更新のフォローが中心です。",
                caution_points=["期限切れタスクが 1 件あります。"],
                next_actions=["顧客定例の前に提案資料を確認する。"],
            )
        )
        feed_service = FakeFeedService([feed_item])
        interest_service = FakeInterestUpdateService(
            [FakeInterestUpdate("Neovim 開発環境", "Neovim docs", ["https://example.com/nvim"])]
        )
        service = BriefingService(
            calendar_service=FakeCalendarService([event]),
            task_service=FakeTaskService([overdue_task, today_task]),
            vector_store=FakeVectorStore([{"source": "docs/proposal.md", "text": "顧客向け提案資料の要点"}]),
            briefing_narrator=narrator,
            feed_service=feed_service,
            feed_properties=FeedProperties(briefing_max_items=20),
            interest_update_service=interest_service,
            reminder_service=FakeReminderService([reminder]),
            memory_service=FakeMemoryService([memory]),
        )

        briefing = service.briefing_for(target_date)

        self.assertEqual(target_date, briefing.date)
        self.assertEqual([event], briefing.events)
        self.assertEqual([overdue_task, today_task], briefing.open_tasks)
        self.assertEqual([overdue_task], briefing.overdue_tasks)
        self.assertEqual(
            [
                "docs/proposal.md | 顧客向け提案資料の要点",
                "memory:mem-1 | 顧客定例では価格改定の説明を優先する",
            ],
            briefing.related_documents,
        )
        self.assertEqual([reminder], briefing.reminders)
        self.assertEqual([feed_item], briefing.feed_items)
        self.assertEqual(["Neovim 開発環境 | Neovim docs | https://example.com/nvim"], briefing.interest_updates)
        self.assertEqual("午前は顧客定例、午後は提案書更新のフォローが中心です。", briefing.overview)
        self.assertEqual(["期限切れタスクが 1 件あります。"], briefing.caution_points)
        self.assertEqual(["顧客定例の前に提案資料を確認する。"], briefing.next_actions)
        self.assertEqual([target_date], service.calendar_service.list_events_for_date_calls)
        self.assertEqual(
            [(datetime(2026, 3, 26, tzinfo=timezone.utc), datetime(2026, 3, 27, 23, 59, 59, tzinfo=timezone.utc), 20)],
            feed_service.calls,
        )
        self.assertEqual([24], interest_service.calls)
        self.assertEqual("顧客定例 提案書更新 議事メモ整理", service.vector_store.queries[0][0])
        self.assertEqual([("顧客定例 提案書更新 議事メモ整理", 3)], service.memory_service.searches)
        self.assertEqual([event], narrator.contexts[0].events)
        self.assertEqual([overdue_task], narrator.contexts[0].overdue_tasks)
        self.assertEqual([feed_item], narrator.contexts[0].feed_items)
        self.assertEqual(["Neovim 開発環境 | Neovim docs | https://example.com/nvim"], narrator.contexts[0].interest_updates)
        self.assertEqual([reminder], narrator.contexts[0].reminders)

    def test_briefing_for_uses_fallback_when_no_events_and_no_tasks(self):
        narrator = FakeNarrator(BriefingNarration("unused", [], []))
        service = BriefingService(
            calendar_service=FakeCalendarService([]),
            task_service=FakeTaskService([]),
            vector_store=FakeVectorStore([]),
            briefing_narrator=narrator,
            feed_service=FakeFeedService([]),
            feed_properties=FeedProperties(briefing_max_items=20),
            interest_update_service=FakeInterestUpdateService([]),
        )

        briefing = service.briefing_for(date(2026, 3, 27))

        self.assertIn("予定も未完了タスクもありません", briefing.overview)
        self.assertEqual([], briefing.events)
        self.assertEqual([], briefing.open_tasks)
        self.assertEqual([], briefing.overdue_tasks)
        self.assertEqual([], briefing.feed_items)
        self.assertEqual([], briefing.interest_updates)
        self.assertEqual([], narrator.contexts)


def _task(task_id: int, title: str, due_date: date):
    return Task(
        id=task_id,
        title=title,
        due_date=due_date,
        priority=1,
        status=TaskStatus.OPEN,
        tags=[],
        created_at=None,
        completed_at=None,
    )


if __name__ == "__main__":
    unittest.main()
