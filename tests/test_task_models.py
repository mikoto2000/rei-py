import unittest
from datetime import date, datetime, timezone

from rei.task_models import Task, TaskQuery, TaskStatus


class TaskModelsTest(unittest.TestCase):
    def test_task_status_matches_java_names(self):
        self.assertEqual(["OPEN", "DONE"], [status.value for status in TaskStatus])

    def test_task_holds_java_record_fields(self):
        now = datetime(2026, 1, 2, 3, 4, tzinfo=timezone.utc)
        task = Task(
            id=1,
            title="設計レビュー",
            due_date=date(2026, 3, 31),
            priority=2,
            status=TaskStatus.OPEN,
            tags=["backend"],
            created_at=now,
            completed_at=None,
        )

        self.assertEqual(1, task.id)
        self.assertEqual("設計レビュー", task.title)
        self.assertEqual(TaskStatus.OPEN, task.status)

    def test_task_query_holds_filter_fields(self):
        query = TaskQuery(priority=2, tag="backend", due_before=date(2026, 3, 31))

        self.assertEqual(2, query.priority)
        self.assertEqual("backend", query.tag)
        self.assertEqual(date(2026, 3, 31), query.due_before)


if __name__ == "__main__":
    unittest.main()
