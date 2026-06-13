from __future__ import annotations

import tempfile
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

from rei.database import SqliteConnectionFactory


@dataclass(frozen=True)
class TemporarySqliteDatabase:
    path: Path
    factory: SqliteConnectionFactory


@contextmanager
def temporary_sqlite_database() -> Iterator[TemporarySqliteDatabase]:
    with tempfile.TemporaryDirectory() as tmpdir:
        path = Path(tmpdir) / "test.db"
        yield TemporarySqliteDatabase(path, SqliteConnectionFactory(path))
