import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from rei.memory_exporter import MemoryExporter
from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


class FakeMemoryService:
    def __init__(self, memories):
        self.memories = memories

    def list_active_with_expiry_check(self):
        return self.memories


class MemoryExporterTest(unittest.TestCase):
    def test_export_creates_markdown_and_jsonl_files(self):
        now = datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)
        exporter = MemoryExporter(
            FakeMemoryService([_memory("m1", "content1", now)]),
            clock=lambda: now,
        )
        with tempfile.TemporaryDirectory() as tmpdir:
            result = exporter.export(Path(tmpdir))

            self.assertEqual(1, result.count)
            self.assertTrue(result.latest_md.exists())
            self.assertTrue(result.dated_md.exists())
            self.assertTrue(result.dated_jsonl.exists())
            self.assertIn("- m1 [KNOWLEDGE] content1", result.latest_md.read_text(encoding="utf-8"))
            row = json.loads(result.dated_jsonl.read_text(encoding="utf-8").strip())

        self.assertEqual("m1", row["id"])
        self.assertEqual("KNOWLEDGE", row["type"])

    def test_export_handles_no_active_memory(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            result = MemoryExporter(FakeMemoryService([])).export(Path(tmpdir))

            self.assertEqual(0, result.count)


def _memory(memory_id, content, now):
    return Memory(
        id=memory_id,
        content=content,
        type=MemoryType.KNOWLEDGE,
        scope=MemoryScope.SHORT_TERM,
        status=MemoryStatus.ACTIVE,
        confidence=0.8,
        expires_at=None,
        created_at=now,
        updated_at=now,
    )


if __name__ == "__main__":
    unittest.main()
