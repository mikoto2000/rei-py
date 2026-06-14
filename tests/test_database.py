import sqlite3
import tempfile
import unittest
from pathlib import Path

from rei.database import Migration, SqliteConnectionFactory, SqliteMigrator, build_database_error_message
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

    def test_connect_loads_optional_sqlite_extension(self):
        calls = []

        class FakeLoader:
            def load(self, connection):
                calls.append(connection)

        with tempfile.TemporaryDirectory() as tmpdir:
            factory = SqliteConnectionFactory(Path(tmpdir) / "test.db", extension_loader=FakeLoader())

            with factory.connect() as connection:
                self.assertEqual((1,), connection.execute("SELECT 1").fetchone())

        self.assertEqual(1, len(calls))

    def test_transaction_commits_successful_work(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            factory = SqliteConnectionFactory(Path(tmpdir) / "test.db")

            with factory.transaction() as connection:
                connection.execute("CREATE TABLE items (name TEXT NOT NULL)")
                connection.execute("INSERT INTO items (name) VALUES ('first')")

            with factory.connect() as connection:
                self.assertEqual((1,), connection.execute("SELECT COUNT(*) FROM items").fetchone())

    def test_transaction_rolls_back_failed_work(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            factory = SqliteConnectionFactory(Path(tmpdir) / "test.db")
            with factory.connect() as connection:
                connection.execute("CREATE TABLE items (name TEXT NOT NULL)")

            with self.assertRaises(RuntimeError):
                with factory.transaction() as connection:
                    connection.execute("INSERT INTO items (name) VALUES ('first')")
                    raise RuntimeError("boom")

            with factory.connect() as connection:
                self.assertEqual((0,), connection.execute("SELECT COUNT(*) FROM items").fetchone())


class SqliteMigratorTest(unittest.TestCase):
    def test_applies_migrations_once_and_records_versions(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            factory = SqliteConnectionFactory(Path(tmpdir) / "test.db")
            migrator = SqliteMigrator(
                factory,
                [
                    Migration(1, "create_items", "CREATE TABLE items (id INTEGER PRIMARY KEY, name TEXT NOT NULL)"),
                    Migration(2, "seed_items", "INSERT INTO items (name) VALUES ('first')"),
                ],
            )

            migrator.migrate()
            migrator.migrate()

            with factory.connect() as connection:
                self.assertEqual((1,), connection.execute("SELECT COUNT(*) FROM items").fetchone())
                self.assertEqual(
                    [(1, "create_items"), (2, "seed_items")],
                    connection.execute("SELECT version, name FROM schema_migrations ORDER BY version").fetchall(),
                )


class DatabaseErrorPolicyTest(unittest.TestCase):
    def test_formats_locked_database_error(self):
        self.assertEqual(
            "SQLite データベースがロックされています。しばらく待ってから再実行してください。",
            build_database_error_message(sqlite3.OperationalError("database is locked")),
        )

    def test_formats_corrupted_database_error(self):
        self.assertEqual(
            "SQLite データベースが破損している可能性があります。バックアップからの復旧を検討してください。",
            build_database_error_message(sqlite3.DatabaseError("file is not a database")),
        )

    def test_formats_schema_mismatch_error(self):
        self.assertEqual(
            "SQLite schema が想定と一致しません。migration の適用状態を確認してください。",
            build_database_error_message(sqlite3.OperationalError("no such table: memories")),
        )

    def test_formats_unknown_database_error(self):
        self.assertEqual(
            "SQLite 操作に失敗しました: boom",
            build_database_error_message(sqlite3.DatabaseError("boom")),
        )


if __name__ == "__main__":
    unittest.main()
