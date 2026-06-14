from __future__ import annotations

import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Callable, TextIO


@dataclass(frozen=True)
class ReminderJob:
    reminder_service: Any
    now_factory: Callable[[], datetime] = lambda: datetime.now(timezone.utc)

    def run_once(self, stdout: TextIO = sys.stdout) -> None:
        now = self.now_factory()
        for reminder in self.reminder_service.find_due(now):
            print(f"リマインド | {_format_datetime(reminder.remind_at)} | {reminder.message}", file=stdout)
            self.reminder_service.mark_notified(reminder.id, now)


def _format_datetime(value: datetime) -> str:
    return value.isoformat().replace("+00:00", "Z")
