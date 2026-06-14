import io
import unittest

from rei.commands import CommandRegistry
from rei.memory_exporter import ExportResult
from rei.memory_commands import register_memory_commands
from rei.memory_conflict_resolver import ConflictResult, ConflictType
from rei.memory_models import Memory, MemoryScope, MemoryStatus, MemoryType


class FakeMemoryService:
    def __init__(self, memories):
        self.memories = memories
        self.search_calls = []
        self.updated_statuses = []
        self.saved_memories = []

    def list_active_with_expiry_check(self):
        return self.memories

    def search(self, query, limit):
        self.search_calls.append((query, limit))
        return self.memories

    def find_by_id(self, memory_id):
        return next((memory for memory in self.memories if memory.id == memory_id), None)

    def update_status(self, memory_id, status):
        self.updated_statuses.append((memory_id, status))
        return True

    def save(self, memory):
        self.saved_memories.append(memory)
        return memory


class FakeConsolidator:
    def __init__(self, candidates=None, summary="summary"):
        self.candidates = [] if candidates is None else candidates
        self.summary = summary
        self.summarize_calls = []

    def extract_candidates(self):
        return self.candidates

    def summarize(self, conversation):
        self.summarize_calls.append(conversation)
        return self.summary


class FakeSensitiveInfoDetector:
    def __init__(self, sensitive=False):
        self.sensitive = sensitive

    def contains_sensitive_info(self, content):
        return self.sensitive


class FakeConflictResolver:
    def __init__(self, conflict_type=ConflictType.NONE):
        self.conflict_type = conflict_type
        self.calls = []

    def check(self, candidate, active):
        self.calls.append((candidate, active))
        return ConflictResult(self.conflict_type, None, 0.2)


class FakeMemoryExporter:
    def __init__(self, result):
        self.result = result
        self.export_dirs = []

    def export(self, export_directory):
        self.export_dirs.append(export_directory)
        return self.result


class MemoryCommandsTest(unittest.TestCase):
    def test_memory_list_shows_empty_message_when_no_memory(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("保存済みの記憶はありません\n", stdout.getvalue())

    def test_memory_list_shows_preview_when_memories_exist(self):
        registry = CommandRegistry()
        register_memory_commands(
            registry,
            FakeMemoryService([_memory("1", "abc")]),
        )
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory list", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("1 | KNOWLEDGE | abc\n", stdout.getvalue())

    def test_memory_search_validates_empty_query(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch('/memory search ""', stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("検索クエリを入力してください\n", stdout.getvalue())

    def test_memory_search_validates_too_long_query(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory search " + ("a" * 201), stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("検索クエリは 200 文字以内で入力してください\n", stdout.getvalue())

    def test_memory_search_shows_no_result_message(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory search java", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("該当する記憶が見つかりませんでした\n", stdout.getvalue())

    def test_memory_search_shows_results_and_uses_limit(self):
        service = FakeMemoryService([_memory("1", "java tips")])
        registry = CommandRegistry()
        register_memory_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory search --limit 3 java", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("java", 3)], service.search_calls)
        self.assertEqual("1 | KNOWLEDGE | java tips\n", stdout.getvalue())

    def test_memory_forget_validates_blank_id(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch('/memory forget ""', stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("有効な記憶 ID を入力してください\n", stdout.getvalue())

    def test_memory_forget_shows_not_found_message(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([]))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory forget missing", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("指定された ID の記憶が見つかりません\n", stdout.getvalue())

    def test_memory_forget_shows_already_deleted_message(self):
        registry = CommandRegistry()
        register_memory_commands(registry, FakeMemoryService([_memory("deleted", "x", status=MemoryStatus.DELETED)]))
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory forget deleted", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("指定された記憶はすでに削除済みです\n", stdout.getvalue())

    def test_memory_forget_updates_status(self):
        service = FakeMemoryService([_memory("1", "x")])
        registry = CommandRegistry()
        register_memory_commands(registry, service)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory forget 1", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([("1", MemoryStatus.DELETED)], service.updated_statuses)
        self.assertEqual("記憶 1 を削除しました\n", stdout.getvalue())

    def test_memory_export_prints_no_target_message_when_count_zero(self):
        registry = CommandRegistry()
        register_memory_commands(
            registry,
            FakeMemoryService([]),
            memory_exporter=FakeMemoryExporter(ExportResult(None, None, None, 0)),
        )
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory export", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual("エクスポート対象の記憶がありません\n", stdout.getvalue())

    def test_memory_export_prints_result_and_uses_dir(self):
        registry = CommandRegistry()
        exporter = FakeMemoryExporter(ExportResult("latest.md", "dated.md", "dated.jsonl", 2))
        register_memory_commands(registry, FakeMemoryService([]), memory_exporter=exporter)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory export --dir out", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual(["out"], [str(path) for path in exporter.export_dirs])
        self.assertEqual("エクスポート完了: latest.md\n件数: 2\n", stdout.getvalue())

    def test_memory_summarize_does_not_save_without_approve(self):
        service = FakeMemoryService([])
        consolidator = FakeConsolidator([_memory("1", "msg")], summary="summary")
        registry = CommandRegistry()
        register_memory_commands(registry, service, memory_consolidator=consolidator)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory summarize", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([["msg"]], consolidator.summarize_calls)
        self.assertEqual([], service.saved_memories)
        self.assertEqual("summary\n要約は未保存です。保存するには --approve を指定してください\n", stdout.getvalue())

    def test_memory_summarize_saves_when_approved(self):
        service = FakeMemoryService([])
        consolidator = FakeConsolidator([_memory("1", "msg")], summary="summary")
        registry = CommandRegistry()
        register_memory_commands(registry, service, memory_consolidator=consolidator)
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory summarize --approve", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual(1, len(service.saved_memories))
        self.assertEqual(MemoryType.EPISODE_SUMMARY, service.saved_memories[0].type)
        self.assertEqual("要約を記憶として保存しました\n", stdout.getvalue().splitlines(keepends=True)[-1])

    def test_memory_consolidate_does_not_save_without_approve(self):
        service = FakeMemoryService([])
        registry = CommandRegistry()
        register_memory_commands(
            registry,
            service,
            memory_consolidator=FakeConsolidator([_memory("1", "candidate")]),
            sensitive_info_detector=FakeSensitiveInfoDetector(False),
            conflict_resolver=FakeConflictResolver(),
        )
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory consolidate", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([], service.saved_memories)
        self.assertIn("候補は未保存です。保存するには --approve を指定してください", stdout.getvalue())
        self.assertIn("[candidate] KNOWLEDGE | candidate", stdout.getvalue())

    def test_memory_consolidate_saves_when_approved(self):
        service = FakeMemoryService([])
        registry = CommandRegistry()
        register_memory_commands(
            registry,
            service,
            memory_consolidator=FakeConsolidator([_memory("1", "candidate")]),
            sensitive_info_detector=FakeSensitiveInfoDetector(False),
            conflict_resolver=FakeConflictResolver(),
        )

        exit_code = registry.dispatch("/memory consolidate --approve", stdout=io.StringIO(), stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual(["candidate"], [memory.content for memory in service.saved_memories])

    def test_memory_consolidate_skips_sensitive_candidate(self):
        service = FakeMemoryService([])
        registry = CommandRegistry()
        register_memory_commands(
            registry,
            service,
            memory_consolidator=FakeConsolidator([_memory("1", "password=secret")]),
            sensitive_info_detector=FakeSensitiveInfoDetector(True),
            conflict_resolver=FakeConflictResolver(),
        )
        stdout = io.StringIO()

        exit_code = registry.dispatch("/memory consolidate --approve", stdout=stdout, stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([], service.saved_memories)
        self.assertIn("[warn] 機微情報を含むためスキップ: password=secret", stdout.getvalue())

    def test_memory_consolidate_skips_duplicate_candidate(self):
        service = FakeMemoryService([])
        registry = CommandRegistry()
        register_memory_commands(
            registry,
            service,
            memory_consolidator=FakeConsolidator([_memory("1", "candidate")]),
            sensitive_info_detector=FakeSensitiveInfoDetector(False),
            conflict_resolver=FakeConflictResolver(ConflictType.DUPLICATE),
        )

        exit_code = registry.dispatch("/memory consolidate --approve", stdout=io.StringIO(), stderr=io.StringIO())

        self.assertEqual(0, exit_code)
        self.assertEqual([], service.saved_memories)


def _memory(memory_id, content, status=MemoryStatus.ACTIVE):
    return Memory(
        id=memory_id,
        content=content,
        type=MemoryType.KNOWLEDGE,
        scope=MemoryScope.SHORT_TERM,
        status=status,
        confidence=0.8,
        expires_at=None,
        created_at=None,
        updated_at=None,
    )


if __name__ == "__main__":
    unittest.main()
