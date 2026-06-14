from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Iterator

from rei.paths import ReiPaths


@dataclass(frozen=True)
class SqliteConnectionFactory:
    db_path: Path
    extension_loader: Any | None = None

    def connect(self) -> sqlite3.Connection:
        ReiPaths.ensure_parent_directory_exists(self.db_path)
        connection = sqlite3.connect(self.db_path)
        if self.extension_loader is not None:
            self.extension_loader.load(connection)
        return connection

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        connection = self.connect()
        try:
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise
        finally:
            connection.close()


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    sql: str


@dataclass(frozen=True)
class SqliteMigrator:
    connection_factory: SqliteConnectionFactory
    migrations: Iterable[Migration]

    def migrate(self) -> None:
        with self.connection_factory.connect() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    name TEXT NOT NULL,
                    applied_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )
            applied_versions = {
                row[0] for row in connection.execute("SELECT version FROM schema_migrations").fetchall()
            }
            for migration in sorted(self.migrations, key=lambda item: item.version):
                if migration.version in applied_versions:
                    continue
                connection.executescript(migration.sql)
                connection.execute(
                    "INSERT INTO schema_migrations (version, name) VALUES (?, ?)",
                    (migration.version, migration.name),
                )


def build_database_error_message(error: BaseException) -> str:
    message = str(error).strip()
    normalized = message.lower()
    if "database is locked" in normalized or "database table is locked" in normalized:
        return "SQLite データベースがロックされています。しばらく待ってから再実行してください。"
    if "file is not a database" in normalized or "database disk image is malformed" in normalized:
        return "SQLite データベースが破損している可能性があります。バックアップからの復旧を検討してください。"
    if (
        "no such table" in normalized
        or "no such column" in normalized
        or "schema" in normalized and "mismatch" in normalized
    ):
        return "SQLite schema が想定と一致しません。migration の適用状態を確認してください。"
    if not message:
        return "SQLite 操作に失敗しました"
    return f"SQLite 操作に失敗しました: {message}"
