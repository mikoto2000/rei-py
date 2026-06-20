from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ReiPaths:
    work_directory: Path = Path.cwd()

    def memory_db_path(self) -> Path:
        return self._dot_rei() / "memory.db"

    def vector_store_db_path(self) -> Path:
        return self._dot_rei() / "vectorstore.db"

    def reminder_db_path(self) -> Path:
        return self._dot_rei() / "reminder.db"

    def feed_db_path(self) -> Path:
        return self._dot_rei() / "feed.db"

    def bluesky_db_path(self) -> Path:
        return self._dot_rei() / "bluesky.db"

    def memory_consolidation_db_path(self) -> Path:
        return self._dot_rei() / "memory-consolidation.db"

    def history_file_path(self) -> Path:
        return self._dot_rei() / "history"

    def config_file_path(self) -> Path:
        return self._dot_rei() / "application.yaml"

    @staticmethod
    def ensure_parent_directory_exists(path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)

    def _dot_rei(self) -> Path:
        return self.work_directory.resolve() / ".rei"
