from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable

from rei.feed_models import FeedBriefingItem, FeedProperties


@dataclass(frozen=True)
class FeedSummaryService:
    feed_service: Any
    page_fetcher: Callable[[FeedBriefingItem], Any]
    summary_generator: Any
    feed_properties: FeedProperties

    def summarize_briefing(self, from_: datetime, to: datetime) -> str:
        items = self.feed_service.list_briefing_items(from_, to, self.feed_properties.briefing_max_items)
        if not items:
            return "昨日 00:00 以降の新着記事はありませんでした"
        try:
            return self.summary_generator.generate(self._build_briefing_prompt(from_, to, items))
        except RuntimeError:
            return "新着記事の要約生成に失敗しました。見出し一覧を確認してください。"

    def summarize_item(self, item_id: int) -> str:
        item = self.feed_service.find_briefing_item(item_id)
        try:
            return self.summary_generator.generate(self._build_item_prompt(item))
        except RuntimeError:
            return "記事要約の生成に失敗しました。タイトルと URL を確認してください。"

    def _build_briefing_prompt(self, from_: datetime, to: datetime, items: list[FeedBriefingItem]) -> str:
        lines = [
            "あなたは RSS/Atom フィードから取得した記事ページ本文をもとに、新着記事の全体要約を行う。",
            "本文取得に失敗した記事はメタデータだけが含まれることがある。その場合は断定しすぎない。",
            "次の形式で日本語で簡潔に返す:",
            "- 今日の主要トピック",
            "- 重要そうな記事",
            "- 後で読む価値が高いもの",
            f"対象期間: {from_} から {to}",
            "記事一覧:",
        ]
        for item in items:
            page = self._fetch_page(item)
            lines.append(f"- {item.published_at} | {item.feed_name} | {item.title} | {item.url} | content={_page_content(page)}")
        return "\n".join(lines).strip()

    def _build_item_prompt(self, item: FeedBriefingItem) -> str:
        page = self._fetch_page(item)
        return "\n".join(
            [
                "あなたは RSS/Atom フィードの記事要約アシスタントです。",
                "次の本文とメタデータを根拠に、重要点を日本語で簡潔に要約してください。",
                f"フィード: {item.feed_name}",
                f"公開日時: {item.published_at}",
                f"タイトル: {item.title}",
                f"URL: {item.url}",
                "本文:",
                _page_content(page),
            ]
        )

    def _fetch_page(self, item: FeedBriefingItem):
        try:
            page = self.page_fetcher(item)
            if page is None or not _page_content(page).strip():
                return _fallback_page(item)
            return page
        except Exception:
            return _fallback_page(item)


def _fallback_page(item: FeedBriefingItem):
    return {"content": f"title={item.title} url={item.url}"}


def _page_content(page: Any) -> str:
    if isinstance(page, dict):
        return str(page.get("content") or "")
    content = getattr(page, "content", "")
    return "" if content is None else str(content)
