import unittest
from datetime import date

from rei.google_tasks import GoogleTasksClient, stable_task_id
from rei.task_models import TaskStatus


class FakeGoogleTasksApi:
    def __init__(self):
        self.calls = []
        self.tasks = {
            "provider-1": {
                "id": "provider-1",
                "title": "資料作成",
                "due": "2026-04-03T00:00:00.000Z",
                "status": "needsAction",
                "updated": "2026-04-01T00:00:00Z",
            }
        }

    def insert_task(self, task_list_id, payload):
        self.calls.append(("insert_task", task_list_id, payload))
        created = {"id": "created-1", "title": payload["title"], "due": payload.get("due"), "status": "needsAction"}
        self.tasks[created["id"]] = created
        return created

    def list_tasks(self, task_list_id, show_completed=False):
        self.calls.append(("list_tasks", task_list_id, show_completed))
        return list(self.tasks.values())

    def update_task(self, task_list_id, provider_id, payload):
        self.calls.append(("update_task", task_list_id, provider_id, payload))
        self.tasks[provider_id] = {**self.tasks[provider_id], **payload}
        return self.tasks[provider_id]

    def delete_task(self, task_list_id, provider_id):
        self.calls.append(("delete_task", task_list_id, provider_id))
        del self.tasks[provider_id]


class GoogleTasksClientTest(unittest.TestCase):
    def test_stable_task_id_matches_java_unsigned_hash_code(self):
        self.assertEqual(205149013, stable_task_id("provider-1"))

    def test_add_inserts_google_task_and_maps_result(self):
        api = FakeGoogleTasksApi()
        client = GoogleTasksClient(api)

        task = client.add("資料作成", date(2026, 4, 3), 2, ["sales"])

        self.assertEqual("資料作成", task.title)
        self.assertEqual(date(2026, 4, 3), task.due_date)
        self.assertEqual(3, task.priority)
        self.assertEqual([], task.tags)
        self.assertEqual(
            [("insert_task", "@default", {"title": "資料作成", "due": "2026-04-03T00:00:00.000Z"})],
            api.calls,
        )

    def test_list_open_maps_google_tasks(self):
        api = FakeGoogleTasksApi()
        client = GoogleTasksClient(api)

        tasks = client.list_open()

        self.assertEqual([stable_task_id("provider-1")], [task.id for task in tasks])
        self.assertEqual(["資料作成"], [task.title for task in tasks])
        self.assertEqual([TaskStatus.OPEN], [task.status for task in tasks])
        self.assertEqual([("list_tasks", "@default", False)], api.calls)

    def test_complete_update_deadline_and_delete_find_provider_task_by_stable_id(self):
        api = FakeGoogleTasksApi()
        client = GoogleTasksClient(api)
        task_id = stable_task_id("provider-1")

        completed = client.complete(task_id)
        updated = client.update_deadline(task_id, None)
        client.delete(task_id)

        self.assertEqual(TaskStatus.DONE, completed.status)
        self.assertEqual(None, updated.due_date)
        self.assertEqual(
            [
                ("list_tasks", "@default", True),
                ("update_task", "@default", "provider-1", {"status": "completed"}),
                ("list_tasks", "@default", True),
                ("update_task", "@default", "provider-1", {"due": None}),
                ("list_tasks", "@default", True),
                ("delete_task", "@default", "provider-1"),
            ],
            api.calls,
        )

    def test_update_applies_non_blank_title_and_due_date(self):
        api = FakeGoogleTasksApi()
        client = GoogleTasksClient(api)
        task_id = stable_task_id("provider-1")

        updated = client.update(task_id, "更新", date(2026, 4, 10), 1, ["ignored"])

        self.assertEqual("更新", updated.title)
        self.assertEqual(date(2026, 4, 10), updated.due_date)
        self.assertEqual(
            [
                ("list_tasks", "@default", True),
                ("update_task", "@default", "provider-1", {"title": "更新", "due": "2026-04-10T00:00:00.000Z"}),
            ],
            api.calls,
        )

    def test_missing_stable_id_reports_error(self):
        client = GoogleTasksClient(FakeGoogleTasksApi())

        with self.assertRaisesRegex(RuntimeError, "Google Task was not found"):
            client.delete(999)


if __name__ == "__main__":
    unittest.main()
