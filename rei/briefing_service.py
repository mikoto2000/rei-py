from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from rei.briefing_models import BriefingContext, DailyBriefing
from rei.feed_models import FeedProperties


@dataclass
class BriefingService:
    calendar_service: Any
    task_service: Any
    vector_store: Any
    briefing_narrator: Any
    feed_service: Any
    feed_properties: FeedProperties
    interest_update_service: Any | None = None
    today_factory: Any | None = None

    def today(self) -> DailyBriefing:
        today_factory = self.today_factory or date.today
        return self.briefing_for(today_factory())

    def briefing_for(self, target_date: date) -> DailyBriefing:
        events = list(self.calendar_service.list_events_for_date(target_date))
        open_tasks = list(self.task_service.list_open())
        overdue_tasks = [task for task in open_tasks if task.due_date is not None and task.due_date < target_date]
        related_documents = self._find_related_documents(events, open_tasks)
        feed_items = self._list_feed_items(target_date)
        interest_updates = self._list_interest_updates()

        if not events and not open_tasks:
            return self._fallback_briefing(target_date, related_documents, feed_items, interest_updates)

        context = BriefingContext(
            date=target_date,
            events=events,
            open_tasks=open_tasks,
            overdue_tasks=overdue_tasks,
            related_documents=related_documents,
            feed_items=feed_items,
            interest_updates=interest_updates,
        )
        narration = self.briefing_narrator.narrate(context)
        return DailyBriefing(
            date=target_date,
            events=events,
            open_tasks=open_tasks,
            overdue_tasks=overdue_tasks,
            related_documents=related_documents,
            feed_items=feed_items,
            interest_updates=interest_updates,
            overview=narration.overview,
            caution_points=narration.caution_points,
            next_actions=narration.next_actions,
        )

    def _fallback_briefing(self, target_date, related_documents, feed_items, interest_updates) -> DailyBriefing:
        return DailyBriefing(
            date=target_date,
            events=[],
            open_tasks=[],
            overdue_tasks=[],
            related_documents=related_documents,
            feed_items=feed_items,
            interest_updates=interest_updates,
            overview="今日は予定も未完了タスクもありません。必要なら先回りで準備や整理を進められます。",
            caution_points=["急ぎの対応は見当たりません。"],
            next_actions=["新しく着手するタスクや確認事項を整理する。"],
        )

    def _find_related_documents(self, events, open_tasks) -> list[str]:
        query = _build_document_query(events, open_tasks)
        if not query:
            return []
        documents = self.vector_store.similarity_search(query, top_k=3)
        formatted = [_format_document(document) for document in documents]
        return list(dict.fromkeys(value for value in formatted if value))

    def _list_feed_items(self, target_date: date):
        from_ = datetime.combine(target_date - timedelta(days=1), time.min, tzinfo=timezone.utc)
        to = datetime.combine(target_date, time.max.replace(microsecond=0), tzinfo=timezone.utc)
        return list(self.feed_service.list_briefing_items(from_, to, self.feed_properties.briefing_max_items))

    def _list_interest_updates(self) -> list[str]:
        if self.interest_update_service is None:
            return []
        updates = self.interest_update_service.list_recent(24)
        return [_format_interest_update(update) for update in updates]


def _build_document_query(events, open_tasks) -> str:
    values = [getattr(event, "summary", "") for event in events]
    values.extend(getattr(task, "title", "") for task in open_tasks)
    return " ".join(value.strip() for value in values if value and value.strip())


def _format_document(document) -> str:
    if isinstance(document, dict):
        source = str(document.get("source") or "")
        text = str(document.get("text") or document.get("content") or "")
    else:
        metadata = getattr(document, "metadata", {}) or {}
        source = str(metadata.get("source") or getattr(document, "source", "") or "")
        text = str(getattr(document, "text", "") or getattr(document, "content", "") or "")

    snippet = " ".join(text.split())
    if len(snippet) > 80:
        snippet = snippet[:80] + "..."
    if source and snippet:
        return f"{source} | {snippet}"
    return source or snippet


def _format_interest_update(update) -> str:
    source_urls = list(getattr(update, "source_urls", []) or [])
    url = "" if not source_urls else f" | {source_urls[0]}"
    return f"{getattr(update, 'topic', '')} | {getattr(update, 'summary', '')}{url}"
