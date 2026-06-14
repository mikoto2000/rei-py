import unittest
from datetime import datetime, timedelta, timezone

from rei.reminder_models import ReminderType
from rei.reminder_service import ReminderService
from tests.database_fixtures import temporary_sqlite_database


class ReminderServiceTest(unittest.TestCase):
    def test_initialize_schema_creates_reminders_table(self):
        with temporary_sqlite_database() as database:
            service = ReminderService(database.factory)
            service.initialize_schema()

            with database.factory.connect() as connection:
                columns = {
                    row[1]
                    for row in connection.execute("PRAGMA table_info(reminders)").fetchall()
                }

        self.assertEqual(
            {
                "id",
                "message",
                "type",
                "remind_at",
                "remind_at_epoch",
                "target_at",
                "minutes_before",
                "notified",
                "created_at",
                "notified_at",
            },
            columns,
        )

    def test_add_at_and_list_active_round_trip(self):
        now = datetime(2026, 3, 26, 9, 0, tzinfo=timezone.utc)
        remind_at = datetime(2026, 3, 27, 9, 0, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            service = ReminderService(database.factory, now_factory=lambda: now)
            service.initialize_schema()

            created = service.add_at("顧客返信", remind_at)
            reminders = service.list_active()

        self.assertEqual(created, reminders[0])
        self.assertEqual(ReminderType.AT_TIME, created.type)
        self.assertFalse(created.notified)
        self.assertEqual(now, created.created_at)

    def test_add_before_calculates_remind_at(self):
        now = datetime(2026, 3, 26, 9, 0, tzinfo=timezone.utc)
        target_at = datetime(2026, 3, 27, 10, 0, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            service = ReminderService(database.factory, now_factory=lambda: now)
            service.initialize_schema()

            created = service.add_before("定例会議の準備", target_at, 15)

        self.assertEqual(ReminderType.BEFORE_TARGET, created.type)
        self.assertEqual(target_at - timedelta(minutes=15), created.remind_at)
        self.assertEqual(target_at, created.target_at)
        self.assertEqual(15, created.minutes_before)

    def test_find_due_orders_by_remind_time_and_mark_notified_hides_from_active_list(self):
        now = datetime(2026, 3, 26, 9, 0, tzinfo=timezone.utc)
        with temporary_sqlite_database() as database:
            service = ReminderService(database.factory, now_factory=lambda: now)
            service.initialize_schema()
            later = service.add_at("later", datetime(2026, 3, 27, 10, 0, tzinfo=timezone.utc))
            earlier = service.add_at("earlier", datetime(2026, 3, 27, 9, 0, tzinfo=timezone.utc))

            due = service.find_due(datetime(2026, 3, 27, 9, 30, tzinfo=timezone.utc))
            notified = service.mark_notified(earlier.id, datetime(2026, 3, 27, 9, 31, tzinfo=timezone.utc))
            active = service.list_active()

        self.assertEqual([earlier.id], [reminder.id for reminder in due])
        self.assertTrue(notified.notified)
        self.assertEqual([later.id], [reminder.id for reminder in active])

    def test_delete_removes_reminder(self):
        with temporary_sqlite_database() as database:
            service = ReminderService(database.factory)
            service.initialize_schema()
            created = service.add_at("delete me", datetime(2026, 3, 27, 9, 0, tzinfo=timezone.utc))

            service.delete(created.id)

            self.assertEqual([], service.list_active())


if __name__ == "__main__":
    unittest.main()
