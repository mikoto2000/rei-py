import io
import unittest

from rei.feed_models import FeedUpdateResult
from rei.feed_update_job import FeedUpdateJob


class FakeFeedUpdateService:
    def update_all(self):
        return [
            FeedUpdateResult(1, "Ok Feed", 2, None),
            FeedUpdateResult(2, "Fail Feed", 0, "failed"),
        ]


class FeedUpdateJobTest(unittest.TestCase):
    def test_run_once_prints_update_results(self):
        stdout = io.StringIO()
        job = FeedUpdateJob(FakeFeedUpdateService())

        job.run_once(stdout=stdout)

        self.assertEqual(
            "feed update | Ok Feed | +2\nfeed update | Fail Feed | error | failed\n",
            stdout.getvalue(),
        )


if __name__ == "__main__":
    unittest.main()
