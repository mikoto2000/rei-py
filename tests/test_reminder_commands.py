import io
import unittest
from datetime import datetime, timedelta, timezone

from rei.commands import CommandRegistry
from rei.reminder_commands import register_reminder_commands
from rei.reminder_models import Reminder, ReminderType


class FakeReminderService:
    def __init__(self):
        self.calls = []
        self.reminder = _reminder(1, "顧客返信", datetime(2026, 3, 27, 9, 0, tzinfo=timezone.utc))

    def add_at(self, message, remind_at):
        self.calls.append(("add_at", message, remind_at))
        return _reminder(1, message, remind_at)

    def add_before(self, message, target_at, minutes_before):
        self.calls.append(("add_before", message, target_at, minutes_before))
        return _reminder(2, message, target_at - timedelta(minutes=minutes_before), ReminderType.BEFORE_TARGET, target_at, minutes_before)

    def list_active(self):
        self.calls.append(("list_active",))
        return [self.reminder]

    def delete(self, reminder_id):
        self.calls.append(("delete", reminder_id))


class ReminderCommandsTest(unittest.TestCase):
    def test_reminder_add_at_delegates_to_service(self):
        service = FakeReminderService()
        registry = CommandRegistry()
        register_reminder_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/reminder add --at 2026-03-27T09:00:00Z 顧客 返信", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual(
            [("add_at", "顧客 返信", datetime(2026, 3, 27, 9, 0, tzinfo=timezone.utc))],
            service.calls,
        )
        self.assertEqual("追加: 1 | 2026-03-27T09:00:00Z | 顧客 返信\n", stdout.getvalue())

    def test_reminder_add_before_delegates_to_service(self):
        service = FakeReminderService()
        registry = CommandRegistry()
        register_reminder_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch(
            "/reminder add --target 2026-03-27T10:00:00Z --minutes-before 15 定例会議の準備",
            stdout=stdout,
            stderr=io.StringIO(),
        )

        self.assertEqual(0, exit_code)
        self.assertEqual(
            [("add_before", "定例会議の準備", datetime(2026, 3, 27, 10, 0, tzinfo=timezone.utc), 15)],
            service.calls,
        )

    def test_reminder_list_prints_active_reminders(self):
        service = FakeReminderService()
        registry = CommandRegistry()
        register_reminder_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/reminder list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("list_active",)], service.calls)
        self.assertEqual("1 | AT_TIME | 2026-03-27T09:00:00Z | 顧客返信\n", stdout.getvalue())

    def test_reminder_list_prints_empty_message(self):
        class EmptyReminderService(FakeReminderService):
            def list_active(self):
                return []

        registry = CommandRegistry()
        register_reminder_commands(registry, EmptyReminderService())
        stdout = io.StringIO()

        exit_code = registry.dispatch("/reminder list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("未通知のリマインドはありません\n", stdout.getvalue())

    def test_reminder_delete_delegates_to_service(self):
        service = FakeReminderService()
        registry = CommandRegistry()
        register_reminder_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/reminder delete 10", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("delete", 10)], service.calls)
        self.assertEqual("削除: 10\n", stdout.getvalue())


def _reminder(reminder_id, message, remind_at, reminder_type=ReminderType.AT_TIME, target_at=None, minutes_before=None):
    return Reminder(
        id=reminder_id,
        message=message,
        type=reminder_type,
        remind_at=remind_at,
        target_at=target_at,
        minutes_before=minutes_before,
        notified=False,
        created_at=datetime(2026, 3, 26, 9, 0, tzinfo=timezone.utc),
        notified_at=None,
    )


if __name__ == "__main__":
    unittest.main()
