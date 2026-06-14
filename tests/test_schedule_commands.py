import io
import unittest

from rei.commands import CommandRegistry
from rei.schedule_commands import register_schedule_commands


class FakeGoogleCalendarService:
    def __init__(self):
        self.calls = []

    def authorize(self):
        self.calls.append(("authorize",))

    def refresh_token(self):
        self.calls.append(("refresh_token",))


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


if __name__ == "__main__":
    unittest.main()
