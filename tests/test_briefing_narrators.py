from __future__ import annotations

import unittest

from rei.briefing_narrators import TemplateBriefingNarrator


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


if __name__ == "__main__":
    unittest.main()
