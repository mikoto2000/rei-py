import unittest
from datetime import datetime, timezone

from rei.feed_article_page_fetcher import DefaultFeedArticlePageFetcher
from rei.feed_models import FeedBriefingItem


class FakeWebPageFetcher:
    def __init__(self, result=None, error=None):
        self.result = result or {"content": "body"}
        self.error = error
        self.calls = []

    def fetch(self, result):
        self.calls.append(result)
        if self.error:
            raise self.error
        return self.result


class FeedArticlePageFetcherTest(unittest.TestCase):
    def test_fetch_delegates_to_web_page_fetcher_with_search_result_shape(self):
        web_page_fetcher = FakeWebPageFetcher()
        fetcher = DefaultFeedArticlePageFetcher(web_page_fetcher)
        item = _item()

        page = fetcher.fetch(item)

        self.assertEqual({"content": "body"}, page)
        self.assertEqual(
            [
                {
                    "title": "Today",
                    "url": "https://example.com/today",
                    "snippet": "",
                    "published_at": "2026-04-22T07:00:00+00:00",
                }
            ],
            web_page_fetcher.calls,
        )

    def test_fetch_wraps_failure_with_java_message(self):
        fetcher = DefaultFeedArticlePageFetcher(FakeWebPageFetcher(error=RuntimeError("boom")))

        with self.assertRaisesRegex(RuntimeError, "記事本文の取得に失敗しました: https://example.com/today"):
            fetcher.fetch(_item())


def _item():
    return FeedBriefingItem(
        id=1,
        title="Today",
        url="https://example.com/today",
        published_at=datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc),
        feed_name="Example Feed",
    )


if __name__ == "__main__":
    unittest.main()
