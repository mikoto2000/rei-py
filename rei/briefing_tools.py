from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class BriefingTools:
    briefing_service: Any

    def daily_briefing(self):
        return self.briefing_service.today()
