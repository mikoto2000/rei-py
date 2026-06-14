from __future__ import annotations

import unittest
from datetime import date, datetime

from rei.briefing_models import BriefingContext, BriefingNarration, DailyBriefing
from rei.feed_models import FeedBriefingItem
from rei.google_calendar import GoogleCalendarEventSummary
from rei.task_models import Task, TaskStatus


class BriefingModelsTest(unittest.TestCase):
    def test_briefing_context_holds_daily_inputs(self):
        event = GoogleCalendarEventSummary(
            id="event-1",
            summary="顧客定例",
            start="2026-06-14T10:00:00+09:00",
            end="2026-06-14T11:00:00+09:00",
            location="会議室",
            status="confirmed",
        )
        task = Task(
            id=1,
            title="提案資料を更新する",
            due_date=date(2026, 6, 14),
            priority=2,
            status=TaskStatus.OPEN,
            tags=["work"],
            created_at=None,
            completed_at=None,
        )
        feed_item = FeedBriefingItem(
            id=2,
            title="Spring AI updates",
            url="https://example.com/feed/2",
            published_at=datetime(2026, 6, 14, 8, 0, 0),
            feed_name="Example Feed",
        )

        context = BriefingContext(
            date=date(2026, 6, 14),
            events=[event],
            open_tasks=[task],
            overdue_tasks=[task],
            related_documents=["docs/proposal.md | 顧客向け提案資料"],
            feed_items=[feed_item],
            interest_updates=["Python | docs | https://example.com/python"],
        )

        self.assertEqual(date(2026, 6, 14), context.date)
        self.assertEqual([event], context.events)
        self.assertEqual([task], context.open_tasks)
        self.assertEqual([task], context.overdue_tasks)
        self.assertEqual(["docs/proposal.md | 顧客向け提案資料"], context.related_documents)
        self.assertEqual([feed_item], context.feed_items)
        self.assertEqual(["Python | docs | https://example.com/python"], context.interest_updates)

    def test_daily_briefing_holds_narration_and_sources(self):
        narration = BriefingNarration(
            overview="午前は顧客定例、午後は資料更新が中心です。",
            caution_points=["期限切れタスクが 1 件あります。"],
            next_actions=["顧客定例の前に提案資料を確認する。"],
        )

        briefing = DailyBriefing(
            date=date(2026, 6, 14),
            events=[],
            open_tasks=[],
            overdue_tasks=[],
            related_documents=[],
            feed_items=[],
            interest_updates=[],
            overview=narration.overview,
            caution_points=narration.caution_points,
            next_actions=narration.next_actions,
        )

        self.assertEqual("午前は顧客定例、午後は資料更新が中心です。", briefing.overview)
        self.assertEqual(["期限切れタスクが 1 件あります。"], briefing.caution_points)
        self.assertEqual(["顧客定例の前に提案資料を確認する。"], briefing.next_actions)


if __name__ == "__main__":
    unittest.main()
