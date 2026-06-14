import unittest

from rei.feed_service import FeedService
from tests.database_fixtures import temporary_sqlite_database


class FeedServiceTest(unittest.TestCase):
    def test_initialize_schema_creates_feed_tables_and_dedupe_index(self):
        with temporary_sqlite_database() as database:
            service = FeedService(database.factory)
            service.initialize_schema()

            with database.factory.connect() as connection:
                tables = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'table'"
                    ).fetchall()
                }
                indexes = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'index'"
                    ).fetchall()
                }

        self.assertTrue({"feeds", "feed_items", "feed_fetch_failures"}.issubset(tables))
        self.assertIn("idx_feed_items_dedupe_key", indexes)


if __name__ == "__main__":
    unittest.main()
