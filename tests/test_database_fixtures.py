import unittest

from tests.database_fixtures import temporary_sqlite_database


class DatabaseFixturesTest(unittest.TestCase):
    def test_temporary_sqlite_database_yields_connection_factory_and_path(self):
        with temporary_sqlite_database() as database:
            with database.factory.connect() as connection:
                connection.execute("CREATE TABLE items (name TEXT NOT NULL)")
                connection.execute("INSERT INTO items (name) VALUES ('first')")

            self.assertTrue(database.path.is_file())

        self.assertFalse(database.path.exists())


if __name__ == "__main__":
    unittest.main()
