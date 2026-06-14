from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from email.utils import parsedate_to_datetime
from typing import Callable
from xml.etree import ElementTree

from rei.feed_models import FetchedFeed, FetchedFeedItem, FeedHttpResponse


class FeedFetchError(RuntimeError):
    def __init__(self, message: str, http_status: int | None = None):
        super().__init__(message)
        self.http_status = http_status


@dataclass(frozen=True)
class FeedFetcher:
    http_fetcher: Callable[[str], FeedHttpResponse]

    def fetch(self, feed_url: str) -> FetchedFeed:
        response = self.http_fetcher(feed_url)
        if response.status_code < 200 or response.status_code >= 300:
            raise FeedFetchError("フィードの取得に失敗しました", response.status_code)
        try:
            root = ElementTree.fromstring(response.body)
        except ElementTree.ParseError as error:
            raise FeedFetchError("フィードの解析に失敗しました", response.status_code) from error
        root_name = _local_name(root.tag)
        if root_name == "rss":
            return self._parse_rss(root)
        if root_name == "feed":
            return self._parse_atom(root)
        raise FeedFetchError("未対応のフィード形式です", response.status_code)

    def _parse_rss(self, root) -> FetchedFeed:
        channel = _child(root, "channel")
        if channel is None:
            raise FeedFetchError("必須要素がありません: channel")
        return FetchedFeed(
            title=_text(channel, "title"),
            site_url=_text(channel, "link"),
            description=_text(channel, "description"),
            items=[
                FetchedFeedItem(
                    title=_text(item, "title"),
                    url=_text(item, "link"),
                    published_at=_parse_date(_first_non_blank(_text(item, "pubDate"), _text(item, "date"))),
                )
                for item in _children(channel, "item")
            ],
        )

    def _parse_atom(self, root) -> FetchedFeed:
        return FetchedFeed(
            title=_text(root, "title"),
            site_url=_atom_link(root),
            description=_first_non_blank(_text(root, "subtitle"), _text(root, "description")),
            items=[
                FetchedFeedItem(
                    title=_text(entry, "title"),
                    url=_atom_link(entry),
                    published_at=_parse_date(_first_non_blank(_text(entry, "published"), _text(entry, "updated"))),
                )
                for entry in _children(root, "entry")
            ],
        )


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def _children(parent, name: str):
    return [child for child in list(parent) if _local_name(child.tag) == name]


def _child(parent, name: str):
    children = _children(parent, name)
    return children[0] if children else None


def _text(parent, name: str) -> str | None:
    child = _child(parent, name)
    if child is None or child.text is None or not child.text.strip():
        return None
    return child.text.strip()


def _atom_link(parent) -> str | None:
    for link in _children(parent, "link"):
        href = link.attrib.get("href")
        rel = link.attrib.get("rel")
        if href and (not rel or rel == "alternate"):
            return href
    return None


def _first_non_blank(first: str | None, second: str | None) -> str | None:
    if first is not None and first.strip():
        return first
    if second is not None and second.strip():
        return second
    return None


def _parse_date(value: str | None) -> datetime | None:
    if value is None or not value.strip():
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        try:
            return parsedate_to_datetime(value)
        except (TypeError, ValueError) as error:
            raise FeedFetchError(f"日時の解析に失敗しました: {value}") from error
