from __future__ import annotations

import unittest
from datetime import date

from rei.briefing_models import BriefingContext
from rei.briefing_narrators import AiBriefingNarrator, TemplateBriefingNarrator
from rei.google_calendar import GoogleCalendarEventSummary
from rei.task_models import Task, TaskStatus


class FakeGenerator:
    def __init__(self, response: str):
        self.response = response
        self.prompts: list[str] = []

    def generate(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.response


class TemplateBriefingNarratorTest(unittest.TestCase):
    def test_fallback_trims_response_and_has_no_actions(self):
        narration = TemplateBriefingNarrator.fallback("  今日は落ち着いた一日です。  ")

        self.assertEqual("今日は落ち着いた一日です。", narration.overview)
        self.assertEqual([], narration.caution_points)
        self.assertEqual([], narration.next_actions)

    def test_fallback_accepts_none(self):
        narration = TemplateBriefingNarrator.fallback(None)

        self.assertEqual("", narration.overview)
        self.assertEqual([], narration.caution_points)
        self.assertEqual([], narration.next_actions)


class AiBriefingNarratorTest(unittest.TestCase):
    def test_narrate_builds_prompt_and_parses_sections(self):
        generator = FakeGenerator(
            """
            OVERVIEW: 午前は顧客定例、午後は提案書更新のフォローが中心です。
            CAUTIONS:
            - 期限切れタスクが 1 件あります。
            - 会議前に提案資料を確認してください。
            NEXT_ACTIONS:
            - 顧客定例の論点を3つに絞る。
            - 提案書更新の期限を見直す。
            """
        )
        narrator = AiBriefingNarrator(generator)

        narration = narrator.narrate(
            BriefingContext(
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
                        due_date=date(2026, 3, 26),
                        priority=1,
                        status=TaskStatus.OPEN,
                        tags=["sales"],
                        created_at=None,
                        completed_at=None,
                    )
                ],
                overdue_tasks=[
                    Task(
                        id=1,
                        title="提案書更新",
                        due_date=date(2026, 3, 26),
                        priority=1,
                        status=TaskStatus.OPEN,
                        tags=["sales"],
                        created_at=None,
                        completed_at=None,
                    )
                ],
                related_documents=["docs/proposal.md | 顧客向け提案資料の要点"],
                feed_items=[],
                interest_updates=[],
            )
        )

        self.assertEqual("午前は顧客定例、午後は提案書更新のフォローが中心です。", narration.overview)
        self.assertEqual(["期限切れタスクが 1 件あります。", "会議前に提案資料を確認してください。"], narration.caution_points)
        self.assertEqual(["顧客定例の論点を3つに絞る。", "提案書更新の期限を見直す。"], narration.next_actions)
        self.assertIn("顧客定例", generator.prompts[0])
        self.assertIn("docs/proposal.md", generator.prompts[0])

    def test_narrate_falls_back_when_response_has_no_overview(self):
        generator = FakeGenerator("自由形式の本文")
        narrator = AiBriefingNarrator(generator)

        narration = narrator.narrate(
            BriefingContext(
                date=date(2026, 3, 27),
                events=[],
                open_tasks=[],
                overdue_tasks=[],
                related_documents=[],
                feed_items=[],
                interest_updates=[],
            )
        )

        self.assertEqual("自由形式の本文", narration.overview)
        self.assertEqual([], narration.caution_points)
        self.assertEqual([], narration.next_actions)


if __name__ == "__main__":
    unittest.main()
