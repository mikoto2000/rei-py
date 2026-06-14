import unittest
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from rei.google_calendar import GoogleCalendarEventSummary, GoogleCalendarService
from rei.settings import Settings


class FakeCalendarClient:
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

    def authorize(self, force_reauthorize=True):
        self.calls.append(("authorize", force_reauthorize))

    def refresh_token(self):
        self.calls.append(("refresh_token",))

    def list_events(self, calendar_id, start, end):
        self.calls.append(("list_events", calendar_id, start, end))
        return [self.event]

    def create_event(self, calendar_id, summary, start, end, location, description):
        self.calls.append(("create_event", calendar_id, summary, start, end, location, description))
        return self.event


class GoogleCalendarServiceTest(unittest.TestCase):
    def test_disabled_calendar_reports_java_message(self):
        service = GoogleCalendarService(_settings(enabled=False), FakeCalendarClient())

        with self.assertRaisesRegex(RuntimeError, "Google Calendar integration is disabled"):
            service.authorize()

    def test_authorize_and_refresh_delegate_to_client(self):
        client = FakeCalendarClient()
        service = GoogleCalendarService(_settings(), client)

        service.authorize()
        service.refresh_token()

        self.assertEqual([("authorize", True), ("refresh_token",)], client.calls)

    def test_parse_datetime_uses_configured_timezone_for_naive_value(self):
        service = GoogleCalendarService(_settings(time_zone="Asia/Tokyo"), FakeCalendarClient())

        parsed = service.parse_datetime("2026-03-23T09:00:00")

        self.assertEqual(datetime(2026, 3, 23, 9, 0, tzinfo=ZoneInfo("Asia/Tokyo")), parsed)

    def test_list_events_for_date_uses_configured_timezone_and_default_calendar(self):
        client = FakeCalendarClient()
        service = GoogleCalendarService(_settings(time_zone="Asia/Tokyo"), client)

        events = service.list_events_for_date(date(2026, 3, 23))

        self.assertEqual([client.event], events)
        self.assertEqual(
            (
                "list_events",
                "primary",
                datetime(2026, 3, 23, 0, 0, tzinfo=ZoneInfo("Asia/Tokyo")),
                datetime(2026, 3, 24, 0, 0, tzinfo=ZoneInfo("Asia/Tokyo")),
            ),
            client.calls[0],
        )

    def test_create_event_validates_end_after_start_and_delegates(self):
        client = FakeCalendarClient()
        service = GoogleCalendarService(_settings(default_calendar_id="work"), client)
        start = datetime(2026, 3, 23, 9, 0, tzinfo=timezone.utc)
        end = start + timedelta(hours=1)

        created = service.create_event("設計", start, end, "room", "desc")

        self.assertEqual(client.event, created)
        self.assertEqual([("create_event", "work", "設計", start, end, "room", "desc")], client.calls)

        with self.assertRaisesRegex(ValueError, "end must be after start"):
            service.create_event("bad", start, start, "", "")


def _settings(enabled=True, time_zone="", default_calendar_id="primary"):
    return Settings(
        openai_base_url="https://example.test/v1",
        openai_api_key="secret",
        chat_model="gpt-test",
        temperature=0.7,
        chat_memory_max_messages=10,
        chat_memory_initialize_schema="always",
        memory_enabled=False,
        google_calendar_enabled=enabled,
        google_calendar_time_zone=time_zone,
        google_calendar_default_calendar_id=default_calendar_id,
    )


if __name__ == "__main__":
    unittest.main()
