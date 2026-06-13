import sqlite3
import tempfile
import unittest
from pathlib import Path

from rei.database import SqliteConnectionFactory
from rei.paths import ReiPaths


class SqliteConnectionFactoryTest(unittest.TestCase):
    def test_connect_creates_memory_database_under_dot_rei(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            db_path = ReiPaths(Path(tmpdir)).memory_db_path()
            factory = SqliteConnectionFactory(db_path)

            with factory.connect() as connection:
                self.assertIsInstance(connection, sqlite3.Connection)
                self.assertEqual((1,), connection.execute("SELECT 1").fetchone())

            self.assertTrue(db_path.is_file())


if __name__ == "__main__":
    unittest.main()
