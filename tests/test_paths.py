import tempfile
import unittest
from pathlib import Path

from rei.paths import ReiPaths


class ReiPathsTest(unittest.TestCase):
    def test_resolves_rei_work_files_under_dot_rei(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            paths = ReiPaths(Path(tmpdir))

            self.assertEqual(Path(tmpdir) / ".rei" / "memory.db", paths.memory_db_path())
            self.assertEqual(Path(tmpdir) / ".rei" / "vectorstore.db", paths.vector_store_db_path())
            self.assertEqual(Path(tmpdir) / ".rei" / "reminder.db", paths.reminder_db_path())
            self.assertEqual(Path(tmpdir) / ".rei" / "feed.db", paths.feed_db_path())
            self.assertEqual(
                Path(tmpdir) / ".rei" / "memory-consolidation.db",
                paths.memory_consolidation_db_path(),
            )
            self.assertEqual(Path(tmpdir) / ".rei" / "history", paths.history_file_path())
            self.assertEqual(Path(tmpdir) / ".rei" / "application.yaml", paths.config_file_path())

    def test_ensure_parent_directory_exists(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / ".rei" / "application.yaml"

            ReiPaths.ensure_parent_directory_exists(path)

            self.assertTrue(path.parent.is_dir())


if __name__ == "__main__":
    unittest.main()
