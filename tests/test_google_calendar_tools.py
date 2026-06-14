import unittest
from datetime import date, datetime, timedelta, timezone

from rei.google_calendar import GoogleCalendarEventSummary
from rei.google_calendar_tools import GoogleCalendarTools


class FakeGoogleCalendarService:
    def __init__(self):
        self.calls = []
        self.event = GoogleCalendarEventSummary(
            id="event-1",
            summary="朝会",
            start="2026-03-23T09:00:00+09:00",
            end="2026-03-23T09:30:00+09:00",
            location="会議室",
            status="confirmed",
        )

    def parse_datetime(self, value):
        return datetime.fromisoformat(value)

    def list_events(self, start, end):
        self.calls.append(("list_events", start, end))
        return [self.event]

    def list_events_for_date(self, target_date):
        self.calls.append(("list_events_for_date", target_date))
        return [self.event]

    def create_event(self, summary, start, end, location, description):
        self.calls.append(("create_event", summary, start, end, location, description))
        return self.event


class GoogleCalendarToolsTest(unittest.TestCase):
    def test_google_calendar_list_events_delegates_to_service(self):
        service = FakeGoogleCalendarService()
        tools = GoogleCalendarTools(service)

        events = tools.google_calendar_list_events("2026-03-23T09:00:00+09:00", "2026-03-23T18:00:00+09:00")

        self.assertEqual([service.event], events)
        self.assertEqual(
            [
                (
                    "list_events",
                    datetime(2026, 3, 23, 9, 0, tzinfo=timezone(timedelta(hours=9))),
                    datetime(2026, 3, 23, 18, 0, tzinfo=timezone(timedelta(hours=9))),
                )
            ],
            service.calls,
        )

    def test_google_calendar_list_events_for_date_delegates_to_service(self):
        service = FakeGoogleCalendarService()
        tools = GoogleCalendarTools(service)

        self.assertEqual([service.event], tools.google_calendar_list_events_for_date("2026-03-23"))
        self.assertEqual([("list_events_for_date", date(2026, 3, 23))], service.calls)

    def test_google_calendar_create_event_delegates_to_service(self):
        service = FakeGoogleCalendarService()
        tools = GoogleCalendarTools(service)

        created = tools.google_calendar_create_event(
            "設計",
            "2026-03-23T09:00:00+09:00",
            "2026-03-23T10:00:00+09:00",
            "会議室",
            "説明",
        )

        self.assertEqual(service.event, created)
        self.assertEqual(
            [
                (
                    "create_event",
                    "設計",
                    datetime(2026, 3, 23, 9, 0, tzinfo=timezone(timedelta(hours=9))),
                    datetime(2026, 3, 23, 10, 0, tzinfo=timezone(timedelta(hours=9))),
                    "会議室",
                    "説明",
                )
            ],
            service.calls,
        )

    def test_google_calendar_create_event_rethrows_failure(self):
        class FailingGoogleCalendarService(FakeGoogleCalendarService):
            def create_event(self, summary, start, end, location, description):
                raise RuntimeError("Google Calendar integration is disabled")

        tools = GoogleCalendarTools(FailingGoogleCalendarService())

        with self.assertRaisesRegex(RuntimeError, "Google Calendar integration is disabled"):
            tools.google_calendar_create_event(
                "設計",
                "2026-03-23T09:00:00+09:00",
                "2026-03-23T10:00:00+09:00",
                "",
                "",
            )


if __name__ == "__main__":
    unittest.main()
