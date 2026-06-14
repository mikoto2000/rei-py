import unittest
from datetime import datetime, timedelta, timezone

from rei.reminder_models import Reminder, ReminderType


class ReminderModelsTest(unittest.TestCase):
    def test_reminder_type_matches_java_names(self):
        self.assertEqual(["AT_TIME", "BEFORE_TARGET"], [reminder_type.value for reminder_type in ReminderType])

    def test_reminder_holds_java_record_fields(self):
        remind_at = datetime(2026, 3, 27, 9, 0, tzinfo=timezone.utc)
        target_at = remind_at + timedelta(hours=1)
        created_at = datetime(2026, 3, 26, 9, 0, tzinfo=timezone.utc)
        notified_at = datetime(2026, 3, 27, 9, 1, tzinfo=timezone.utc)

        reminder = Reminder(
            id=1,
            message="顧客返信",
            type=ReminderType.BEFORE_TARGET,
            remind_at=remind_at,
            target_at=target_at,
            minutes_before=60,
            notified=True,
            created_at=created_at,
            notified_at=notified_at,
        )

        self.assertEqual(1, reminder.id)
        self.assertEqual("顧客返信", reminder.message)
        self.assertEqual(ReminderType.BEFORE_TARGET, reminder.type)
        self.assertEqual(remind_at, reminder.remind_at)
        self.assertEqual(target_at, reminder.target_at)
        self.assertEqual(60, reminder.minutes_before)
        self.assertTrue(reminder.notified)
        self.assertEqual(created_at, reminder.created_at)
        self.assertEqual(notified_at, reminder.notified_at)


if __name__ == "__main__":
    unittest.main()
