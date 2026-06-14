from __future__ import annotations

import unittest
from datetime import date

from rei.briefing_models import DailyBriefing
from rei.briefing_tools import BriefingTools


class FakeBriefingService:
    def __init__(self, briefing):
        self.briefing = briefing
        self.today_calls = 0

    def today(self):
        self.today_calls += 1
        return self.briefing


class BriefingToolsTest(unittest.TestCase):
    def test_daily_briefing_returns_todays_briefing(self):
        expected = DailyBriefing(
            date=date(2026, 3, 27),
            events=[],
            open_tasks=[],
            overdue_tasks=[],
            related_documents=[],
            feed_items=[],
            interest_updates=[],
            overview="今日は予定も未完了タスクもありません。",
            caution_points=["急ぎの対応は見当たりません。"],
            next_actions=["新しく着手するタスクや確認事項を整理する。"],
        )
        service = FakeBriefingService(expected)
        tools = BriefingTools(service)

        actual = tools.daily_briefing()

        self.assertEqual(expected, actual)
        self.assertEqual(1, service.today_calls)


if __name__ == "__main__":
    unittest.main()
