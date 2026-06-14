import unittest
from datetime import datetime, timedelta, timezone

from rei.feed_fetcher import FeedFetchError, FeedFetcher
from rei.feed_models import FeedHttpResponse


class FeedFetcherTest(unittest.TestCase):
    def test_fetch_parses_rss_feed(self):
        fetcher = FeedFetcher(lambda url: FeedHttpResponse(200, _rss()))

        feed = fetcher.fetch("https://example.com/feed.xml")

        self.assertEqual("Example Feed", feed.title)
        self.assertEqual("https://example.com", feed.site_url)
        self.assertEqual("Desc", feed.description)
        self.assertEqual("First Post", feed.items[0].title)
        self.assertEqual("https://example.com/first", feed.items[0].url)
        self.assertEqual(
            datetime(2026, 4, 22, 7, 0, tzinfo=timezone.utc),
            feed.items[0].published_at,
        )

    def test_fetch_parses_atom_feed(self):
        fetcher = FeedFetcher(lambda url: FeedHttpResponse(200, _atom()))

        feed = fetcher.fetch("https://example.com/atom.xml")

        self.assertEqual("Atom Feed", feed.title)
        self.assertEqual("https://example.com", feed.site_url)
        self.assertEqual("Atom Desc", feed.description)
        self.assertEqual("Atom Post", feed.items[0].title)
        self.assertEqual("https://example.com/atom-post", feed.items[0].url)
        self.assertEqual(
            datetime(2026, 4, 22, 16, 0, tzinfo=timezone(timedelta(hours=9))),
            feed.items[0].published_at,
        )

    def test_fetch_raises_when_http_status_is_not_successful(self):
        fetcher = FeedFetcher(lambda url: FeedHttpResponse(503, "unavailable"))

        with self.assertRaisesRegex(FeedFetchError, "フィードの取得に失敗しました") as raised:
            fetcher.fetch("https://example.com/feed.xml")

        self.assertEqual(503, raised.exception.http_status)


def _rss():
    return """
    <rss>
      <channel>
        <title>Example Feed</title>
        <link>https://example.com</link>
        <description>Desc</description>
        <item>
          <title>First Post</title>
          <link>https://example.com/first</link>
          <pubDate>Wed, 22 Apr 2026 07:00:00 GMT</pubDate>
        </item>
      </channel>
    </rss>
    """


def _atom():
    return """
    <feed xmlns="http://www.w3.org/2005/Atom">
      <title>Atom Feed</title>
      <subtitle>Atom Desc</subtitle>
      <link href="https://example.com" rel="alternate" />
      <entry>
        <title>Atom Post</title>
        <link href="https://example.com/atom-post" />
        <published>2026-04-22T16:00:00+09:00</published>
      </entry>
    </feed>
    """


if __name__ == "__main__":
    unittest.main()
