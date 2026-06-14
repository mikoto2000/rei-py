import unittest
from datetime import datetime, timedelta, timezone

from rei.reminder_tools import ReminderTools


class FakeReminderService:
    def __init__(self):
        self.calls = []
        self.reminders = ["reminder"]

    def add_at(self, message, remind_at):
        self.calls.append(("add_at", message, remind_at))
        return "created-at"

    def add_before(self, message, target_at, minutes_before):
        self.calls.append(("add_before", message, target_at, minutes_before))
        return "created-before"

    def list_active(self):
        self.calls.append(("list_active",))
        return self.reminders


class ReminderToolsTest(unittest.TestCase):
    def test_reminder_create_at_and_list_delegate_to_service(self):
        service = FakeReminderService()
        tools = ReminderTools(service)

        created = tools.reminder_create("顧客返信", "2026-03-27T09:00:00Z", None, None)
        listed = tools.reminder_list()

        self.assertEqual("created-at", created)
        self.assertEqual(["reminder"], listed)
        self.assertEqual(
            [
                ("add_at", "顧客返信", datetime(2026, 3, 27, 9, 0, tzinfo=timezone.utc)),
                ("list_active",),
            ],
            service.calls,
        )

    def test_reminder_create_before_target_delegates_to_service(self):
        service = FakeReminderService()
        tools = ReminderTools(service)

        created = tools.reminder_create("定例会議の準備", None, "2026-03-27T10:00:00Z", 15)

        self.assertEqual("created-before", created)
        self.assertEqual(
            [("add_before", "定例会議の準備", datetime(2026, 3, 27, 10, 0, tzinfo=timezone.utc), 15)],
            service.calls,
        )

    def test_reminder_create_requires_at_or_target_minutes_before(self):
        tools = ReminderTools(FakeReminderService())

        with self.assertRaisesRegex(ValueError, "--at か --target と --minutes-before"):
            tools.reminder_create("bad", None, None, None)


if __name__ == "__main__":
    unittest.main()
