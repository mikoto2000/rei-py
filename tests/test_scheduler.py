from __future__ import annotations

import unittest

from rei.scheduler import ManualScheduler, ScheduledJob


class ManualSchedulerTest(unittest.TestCase):
    def test_register_stores_job_definition(self):
        scheduler = ManualScheduler()

        scheduler.register("feed-update", "0 0 4 * * *", lambda: None, enabled=True)

        self.assertEqual(
            [ScheduledJob("feed-update", "0 0 4 * * *", scheduler.jobs[0].run, True)],
            scheduler.jobs,
        )

    def test_run_once_runs_enabled_job_by_name(self):
        calls = []
        scheduler = ManualScheduler()
        scheduler.register("feed-update", "0 0 4 * * *", lambda: calls.append("feed"), enabled=True)

        self.assertTrue(scheduler.run_once("feed-update"))

        self.assertEqual(["feed"], calls)

    def test_run_once_skips_disabled_job(self):
        calls = []
        scheduler = ManualScheduler()
        scheduler.register("feed-update", "0 0 4 * * *", lambda: calls.append("feed"), enabled=False)

        self.assertFalse(scheduler.run_once("feed-update"))

        self.assertEqual([], calls)

    def test_run_once_returns_false_for_unknown_job(self):
        self.assertFalse(ManualScheduler().run_once("missing"))


if __name__ == "__main__":
    unittest.main()
