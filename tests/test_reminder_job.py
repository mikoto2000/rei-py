import io
import unittest
from datetime import datetime, timezone

from rei.reminder_job import ReminderJob
from rei.reminder_models import Reminder, ReminderType


class FakeReminderService:
    def __init__(self, reminders):
        self.reminders = reminders
        self.marked = []

    def find_due(self, now):
        return self.reminders

    def mark_notified(self, reminder_id, notified_at):
        self.marked.append((reminder_id, notified_at))


class ReminderJobTest(unittest.TestCase):
    def test_run_once_prints_due_reminders_and_marks_notified(self):
        now = datetime(2026, 3, 27, 9, 0, tzinfo=timezone.utc)
        reminder = Reminder(
            id=1,
            message="顧客返信",
            type=ReminderType.AT_TIME,
            remind_at=now,
            target_at=None,
            minutes_before=None,
            notified=False,
            created_at=now,
            notified_at=None,
        )
        service = FakeReminderService([reminder])
        stdout = io.StringIO()
        job = ReminderJob(service, now_factory=lambda: now)

        job.run_once(stdout=stdout)

        self.assertEqual("リマインド | 2026-03-27T09:00:00Z | 顧客返信\n", stdout.getvalue())
        self.assertEqual([(1, now)], service.marked)


if __name__ == "__main__":
    unittest.main()
