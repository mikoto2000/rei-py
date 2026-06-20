from __future__ import annotations

import unittest

from rei.background_jobs import (
    register_bluesky_reply_scheduler,
    register_feed_update_job,
    register_interest_discovery_job,
    register_reminder_job,
)
from rei.scheduler import ManualScheduler


class FakeFeedUpdateJob:
    def __init__(self):
        self.calls = 0

    def run_once(self):
        self.calls += 1


class FakeReminderJob:
    def __init__(self):
        self.calls = 0

    def run_once(self):
        self.calls += 1


class FakeInterestDiscoveryJob:
    def __init__(self):
        self.calls = 0

    def run(self):
        self.calls += 1


class FakeBlueskyReplyScheduler:
    def __init__(self):
        self.calls = 0

    def run(self):
        self.calls += 1


class BackgroundJobsTest(unittest.TestCase):
    def test_register_feed_update_job_registers_default_cron(self):
        scheduler = ManualScheduler()
        job = FakeFeedUpdateJob()

        register_feed_update_job(scheduler, job)

        self.assertEqual("feed-update", scheduler.jobs[0].name)
        self.assertEqual("0 0 4 * * *", scheduler.jobs[0].cron)
        self.assertTrue(scheduler.jobs[0].enabled)
        scheduler.run_once("feed-update")
        self.assertEqual(1, job.calls)

    def test_register_feed_update_job_can_be_disabled(self):
        scheduler = ManualScheduler()
        job = FakeFeedUpdateJob()

        register_feed_update_job(scheduler, job, enabled=False)

        self.assertFalse(scheduler.run_once("feed-update"))
        self.assertEqual(0, job.calls)

    def test_register_reminder_job_registers_default_cron(self):
        scheduler = ManualScheduler()
        job = FakeReminderJob()

        register_reminder_job(scheduler, job)

        self.assertEqual("reminder", scheduler.jobs[0].name)
        self.assertEqual("* * * * *", scheduler.jobs[0].cron)
        scheduler.run_once("reminder")
        self.assertEqual(1, job.calls)

    def test_register_interest_discovery_job_registers_default_cron(self):
        scheduler = ManualScheduler()
        job = FakeInterestDiscoveryJob()

        register_interest_discovery_job(scheduler, job)

        self.assertEqual("interest-discovery", scheduler.jobs[0].name)
        self.assertEqual("0 0 7 * * *", scheduler.jobs[0].cron)
        scheduler.run_once("interest-discovery")
        self.assertEqual(1, job.calls)

    def test_register_bluesky_reply_scheduler_registers_default_cron(self):
        scheduler = ManualScheduler()
        job = FakeBlueskyReplyScheduler()

        register_bluesky_reply_scheduler(scheduler, job)

        self.assertEqual("bluesky-reply", scheduler.jobs[0].name)
        self.assertEqual("*/15 * * * *", scheduler.jobs[0].cron)
        scheduler.run_once("bluesky-reply")
        self.assertEqual(1, job.calls)


if __name__ == "__main__":
    unittest.main()
