from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any


@dataclass(frozen=True)
class ReminderTools:
    reminder_service: Any

    def reminder_create(
        self,
        message: str,
        remindAt: str | None,
        targetAt: str | None,
        minutesBefore: int | None,
    ):
        if remindAt is not None and remindAt.strip() and targetAt is None and minutesBefore is None:
            return self.reminder_service.add_at(message, _parse_datetime(remindAt))
        if (remindAt is None or not remindAt.strip()) and targetAt is not None and targetAt.strip() and minutesBefore is not None:
            return self.reminder_service.add_before(message, _parse_datetime(targetAt), minutesBefore)
        raise ValueError("--at か --target と --minutes-before の組み合わせを指定してください")

    def reminder_list(self):
        return self.reminder_service.list_active()


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))
