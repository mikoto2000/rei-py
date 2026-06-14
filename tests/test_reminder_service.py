import unittest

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


if __name__ == "__main__":
    unittest.main()
