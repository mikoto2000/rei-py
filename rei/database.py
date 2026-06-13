from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from pathlib import Path

from rei.paths import ReiPaths


@dataclass(frozen=True)
class SqliteConnectionFactory:
    db_path: Path

    def connect(self) -> sqlite3.Connection:
        ReiPaths.ensure_parent_directory_exists(self.db_path)
        return sqlite3.connect(self.db_path)
