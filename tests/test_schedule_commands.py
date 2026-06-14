import io
import unittest
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from rei.commands import CommandRegistry
from rei.google_calendar import GoogleCalendarEventSummary
from rei.schedule_commands import register_schedule_commands


class FakeGoogleCalendarService:
    def __init__(self):
        self.calls = []

    def authorize(self):
        self.calls.append(("authorize",))

    def refresh_token(self):
        self.calls.append(("refresh_token",))

    def list_events_for_date(self, target_date):
        self.calls.append(("list_events_for_date", target_date))
        return [_event()]

    def list_events(self, start, end):
        self.calls.append(("list_events", start, end))
        return [_event()]

    def create_event(self, summary, start, end, location, description):
        self.calls.append(("create_event", summary, start, end, location, description))
        return _event()

    def parse_datetime(self, value):
        parsed = datetime.fromisoformat(value)
        if parsed.tzinfo is None:
            return parsed.replace(tzinfo=ZoneInfo("Asia/Tokyo"))
        return parsed

    def zone_info(self):
        return ZoneInfo("Asia/Tokyo")


class ScheduleCommandsTest(unittest.TestCase):
    def test_schedule_auth_delegates_to_service(self):
        service = FakeGoogleCalendarService()
        registry = CommandRegistry()
        register_schedule_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/schedule auth", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("authorize",)], service.calls)
        self.assertEqual("Google Calendar の認可が完了しました\n", stdout.getvalue())

    def test_schedule_refresh_token_delegates_to_service(self):
        service = FakeGoogleCalendarService()
        registry = CommandRegistry()
        register_schedule_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/schedule refresh-token", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("refresh_token",)], service.calls)
        self.assertEqual("Google Calendar のトークンを更新しました\n", stdout.getvalue())

    def test_schedule_list_with_date_delegates_to_service(self):
        service = FakeGoogleCalendarService()
        registry = CommandRegistry()
        register_schedule_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/schedule list --date 2026-03-23", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("list_events_for_date", date(2026, 3, 23))], service.calls)
        self.assertEqual("event-1 | 2026-03-23T09:00:00+09:00 | 2026-03-23T09:30:00+09:00 | 朝会 | 会議室\n", stdout.getvalue())

    def test_schedule_list_with_from_to_delegates_to_service(self):
        service = FakeGoogleCalendarService()
        registry = CommandRegistry()
        register_schedule_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/schedule list --from 2026-03-23T09:00:00+09:00 --to 2026-03-23T18:00:00+09:00",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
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

    def test_schedule_list_prints_empty_message(self):
        class EmptyGoogleCalendarService(FakeGoogleCalendarService):
            def list_events(self, start, end):
                return []

        registry = CommandRegistry()
        register_schedule_commands(registry, EmptyGoogleCalendarService())
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/schedule list --from 2026-03-23T09:00:00 --to 2026-03-23T18:00:00",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual("予定はありません\n", stdout.getvalue())

    def test_schedule_list_prints_user_facing_error(self):
        class FailingGoogleCalendarService(FakeGoogleCalendarService):
            def list_events(self, start, end):
                raise RuntimeError("Google Calendar integration is disabled")

        registry = CommandRegistry()
        register_schedule_commands(registry, FailingGoogleCalendarService())
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/schedule list --from 2026-03-23T09:00:00+09:00 --to 2026-03-23T10:00:00+09:00",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual(
            "[error] Google Calendar の予定一覧取得に失敗しました: Google Calendar integration is disabled\n",
            stdout.getvalue(),
        )

    def test_schedule_add_delegates_to_service(self):
        service = FakeGoogleCalendarService()
        registry = CommandRegistry()
        register_schedule_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/schedule add --start 2026-03-23T09:00:00+09:00 --end 2026-03-23T10:00:00+09:00 "
            "--location 会議室 --description 朝の会議 設計 レビュー",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        start = datetime(2026, 3, 23, 9, 0, tzinfo=timezone(timedelta(hours=9)))
        end = datetime(2026, 3, 23, 10, 0, tzinfo=timezone(timedelta(hours=9)))
        self.assertEqual(0, exit_code)
        self.assertEqual([("create_event", "設計 レビュー", start, end, "会議室", "朝の会議")], service.calls)
        self.assertEqual("作成しました: event-1 | 朝会 | 2026-03-23T09:00:00+09:00\n", stdout.getvalue())

    def test_schedule_add_prints_user_facing_error(self):
        class FailingGoogleCalendarService(FakeGoogleCalendarService):
            def create_event(self, summary, start, end, location, description):
                raise RuntimeError("Google Calendar integration is disabled")

        registry = CommandRegistry()
        register_schedule_commands(registry, FailingGoogleCalendarService())
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/schedule add --start 2026-03-23T09:00:00+09:00 --end 2026-03-23T10:00:00+09:00 設計",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual(
            "[error] Google Calendar への予定追加に失敗しました: Google Calendar integration is disabled\n",
            stdout.getvalue(),
        )


def _event():
    return GoogleCalendarEventSummary(
        id="event-1",
        summary="朝会",
        start="2026-03-23T09:00:00+09:00",
        end="2026-03-23T09:30:00+09:00",
        location="会議室",
        status="confirmed",
    )


if __name__ == "__main__":
    unittest.main()
