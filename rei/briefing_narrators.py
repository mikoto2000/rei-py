from __future__ import annotations

from rei.briefing_models import BriefingNarration


class TemplateBriefingNarrator:
    @staticmethod
    def fallback(response: str | None) -> BriefingNarration:
        return BriefingNarration(
            overview=(response or "").strip(),
            caution_points=[],
            next_actions=[],
        )
