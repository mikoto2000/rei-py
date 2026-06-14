from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any


@dataclass(frozen=True)
class GoogleCalendarTools:
    google_calendar_service: Any

    def google_calendar_list_events(self, from_: str, to: str):
        return self.google_calendar_service.list_events(
            self.google_calendar_service.parse_datetime(from_),
            self.google_calendar_service.parse_datetime(to),
        )

    def google_calendar_list_events_for_date(self, date_: str):
        return self.google_calendar_service.list_events_for_date(date.fromisoformat(date_))

    def google_calendar_create_event(
        self,
        summary: str,
        start: str,
        end: str,
        location: str,
        description: str,
    ):
        return self.google_calendar_service.create_event(
            summary,
            self.google_calendar_service.parse_datetime(start),
            self.google_calendar_service.parse_datetime(end),
            location,
            description,
        )
