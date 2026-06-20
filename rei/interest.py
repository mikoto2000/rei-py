from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from rei.conversation_history import ConversationSnippet
from rei.database import SqliteConnectionFactory


@dataclass(frozen=True)
class InterestProperties:
    enabled: bool = False
    lookback_days: int = 7
    message_limit: int = 200
    min_score: float = 0.6
    max_topics: int = 3
    recent_hours: int = 24
    vector_top_k: int = 3
    web_top_k: int = 5
    topic_update_interval_hours: int = 24
    past_query_lookback_days: int = 7


@dataclass(frozen=True)
class InterestTopicCandidate:
    topic: str
    reason: str
    search_query: str
    score: float


@dataclass(frozen=True)
class InterestUpdate:
    id: int
    topic: str
    reason: str
    search_query: str
    summary: str
    source_urls: list[str]
    created_at: str


@dataclass(frozen=True)
class LlmInterestTopicExtractor:
    chat_model: Any

    def extract(
        self,
        snippets: list[ConversationSnippet],
        *,
        max_topics: int,
        past_queries: list[str] | None = None,
    ) -> list[InterestTopicCandidate]:
        if not snippets:
            return []
        prompt = self._build_prompt(snippets, max_topics, past_queries or [])
        response = self.chat_model.invoke(prompt)
        return parse_interest_topic_candidates(_response_text(response))

    def _build_prompt(
        self,
        snippets: list[ConversationSnippet],
        max_topics: int,
        past_queries: list[str],
    ) -> str:
        conversation = "\n".join(
            f"- [{snippet.timestamp_ms}] {snippet.content}"
            for snippet in snippets
        )
        return "\n".join(
            [
                "Extract candidate interest topics from user conversation history for later web search.",
                "Requirements:",
                "- Output must be a JSON array only.",
                f"- Maximum {max_topics} items.",
                "- Each item must contain topic, reason, searchQuery, score.",
                "- score must be between 0.0 and 1.0.",
                "- Return [] when no candidate exists.",
                _past_queries_section(past_queries),
                "Conversation history:",
                conversation,
            ]
        ).strip()


@dataclass(frozen=True)
class ConversationInterestService:
    conversation_history_service: Any
    interest_topic_extractor: Any
    properties: InterestProperties

    def discover_candidates(self, past_queries: list[str] | None = None) -> list[InterestTopicCandidate]:
        return self._discover_candidates(past_queries or [], self.properties.max_topics, self.properties.min_score)

    def discover_fallback_candidates(self, past_queries: list[str] | None = None) -> list[InterestTopicCandidate]:
        broadened_max_topics = max(self.properties.max_topics * 2, self.properties.max_topics)
        broadened_min_score = max(0.0, self.properties.min_score - 0.2)
        return self._discover_candidates(past_queries or [], broadened_max_topics, broadened_min_score)

    def _discover_candidates(
        self,
        past_queries: list[str],
        max_topics: int,
        min_score: float,
    ) -> list[InterestTopicCandidate]:
        snippets = self.conversation_history_service.find_recent_user_messages(
            lookback_days=self.properties.lookback_days,
            limit=self.properties.message_limit,
        )
        extracted = self.interest_topic_extractor.extract(
            snippets,
            max_topics=max_topics,
            past_queries=past_queries,
        )
        return [
            candidate
            for candidate in extracted
            if candidate.score >= min_score
        ][:max_topics]


@dataclass(frozen=True)
class InterestUpdateService:
    connection_factory: SqliteConnectionFactory
    now_ms: Any = lambda: int(time.time() * 1000)

    def __post_init__(self) -> None:
        self.initialize_schema()

    def initialize_schema(self) -> None:
        with self.connection_factory.transaction() as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS interest_updates (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    topic TEXT NOT NULL,
                    reason TEXT NOT NULL,
                    search_query TEXT NOT NULL UNIQUE,
                    summary TEXT NOT NULL,
                    source_urls TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )

    def exists_by_search_query(self, search_query: str) -> bool:
        with self.connection_factory.connect() as connection:
            row = connection.execute(
                "SELECT COUNT(*) FROM interest_updates WHERE search_query = ?",
                (search_query,),
            ).fetchone()
        return int(row[0]) > 0

    def exists_by_topic_within_hours(self, topic: str, hours: int) -> bool:
        cutoff = _iso_from_ms(self.now_ms() - hours * 60 * 60 * 1000)
        with self.connection_factory.connect() as connection:
            row = connection.execute(
                """
                SELECT COUNT(*) FROM interest_updates
                WHERE topic = ? AND created_at >= ?
                """,
                (topic, cutoff),
            ).fetchone()
        return int(row[0]) > 0

    def list_recent_search_queries(self, days: int) -> list[str]:
        cutoff = _iso_from_ms(self.now_ms() - days * 24 * 60 * 60 * 1000)
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT DISTINCT search_query
                FROM interest_updates
                WHERE created_at >= ?
                ORDER BY created_at DESC
                """,
                (cutoff,),
            ).fetchall()
        return [str(row[0]) for row in rows]

    def save(
        self,
        topic: str,
        reason: str,
        search_query: str,
        summary: str,
        source_urls: list[str],
    ) -> InterestUpdate:
        return self.save_with_created_at(topic, reason, search_query, summary, source_urls, self.now_ms())

    def save_with_created_at(
        self,
        topic: str,
        reason: str,
        search_query: str,
        summary: str,
        source_urls: list[str],
        created_at_ms: int,
    ) -> InterestUpdate:
        created_at = _iso_from_ms(created_at_ms)
        with self.connection_factory.transaction() as connection:
            cursor = connection.execute(
                """
                INSERT INTO interest_updates (topic, reason, search_query, summary, source_urls, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (topic, reason, search_query, summary, "\n".join(source_urls), created_at),
            )
            row_id = int(cursor.lastrowid)
        return InterestUpdate(row_id, topic, reason, search_query, summary, list(source_urls), created_at)

    def list_recent(self, recent_hours: int) -> list[InterestUpdate]:
        cutoff = _iso_from_ms(self.now_ms() - recent_hours * 60 * 60 * 1000)
        with self.connection_factory.connect() as connection:
            rows = connection.execute(
                """
                SELECT id, topic, reason, search_query, summary, source_urls, created_at
                FROM interest_updates
                WHERE created_at >= ?
                ORDER BY created_at DESC, id DESC
                """,
                (cutoff,),
            ).fetchall()
        return [_row_to_interest_update(row) for row in rows]


@dataclass(frozen=True)
class InterestDiscoveryJob:
    conversation_interest_service: Any
    search_knowledge_service: Any
    interest_update_service: Any
    properties: InterestProperties

    def run(self) -> list[InterestUpdate]:
        return self._discover(force=False, progress_listener=lambda message: None)

    def discover_now(self, progress_listener=None) -> list[InterestUpdate]:
        return self._discover(force=True, progress_listener=progress_listener or (lambda message: None))

    def _discover(self, *, force: bool, progress_listener) -> list[InterestUpdate]:
        if not force and not self.properties.enabled:
            return []

        past_queries = self.interest_update_service.list_recent_search_queries(
            self.properties.past_query_lookback_days
        )

        progress_listener("候補トピックを抽出しています...")
        candidates = self.conversation_interest_service.discover_candidates(past_queries)
        progress_listener(f"候補トピックを {len(candidates)} 件抽出しました")
        used_fallback_candidates = False
        if not candidates:
            progress_listener("候補が 0 件だったため、条件を広げて再抽出しています...")
            candidates = self.conversation_interest_service.discover_fallback_candidates(past_queries)
            progress_listener(f"再抽出で候補トピックを {len(candidates)} 件抽出しました")
            used_fallback_candidates = True

        saved_updates = self._process_candidates(candidates, progress_listener)
        if not saved_updates and not used_fallback_candidates:
            progress_listener("更新が 0 件だったため、条件を広げて再抽出しています...")
            fallback_candidates = self.conversation_interest_service.discover_fallback_candidates(past_queries)
            progress_listener(f"再抽出で候補トピックを {len(fallback_candidates)} 件抽出しました")
            saved_updates = self._process_candidates(fallback_candidates, progress_listener)
        return saved_updates

    def _process_candidates(self, candidates: list[InterestTopicCandidate], progress_listener) -> list[InterestUpdate]:
        saved_updates = []
        total = len(candidates)
        for index, candidate in enumerate(candidates, start=1):
            prefix = f"{index}/{total} 件目"
            skip_reason = self._skip_reason(candidate)
            if skip_reason is not None:
                progress_listener(f"{prefix} はスキップ（{skip_reason}）: {candidate.topic}")
                continue
            try:
                progress_listener(f"{prefix} を検索しています: {candidate.topic}")
                result = self.search_knowledge_service.search(
                    candidate.search_query,
                    self.properties.vector_top_k,
                    self.properties.web_top_k,
                    None,
                    None,
                )
                pages = result.web_context.all_results()
                if not pages:
                    progress_listener(f"{prefix} は結果なし: {candidate.topic}")
                    continue
                saved_updates.append(
                    self.interest_update_service.save(
                        candidate.topic,
                        candidate.reason,
                        candidate.search_query,
                        _summarize_pages(pages),
                        [page.url for page in pages],
                    )
                )
                progress_listener(f"{prefix} を追加しました: {candidate.topic}")
            except Exception:
                progress_listener(f"{prefix} の処理に失敗しました: {candidate.topic}")
        return saved_updates

    def _skip_reason(self, candidate: InterestTopicCandidate) -> str | None:
        if self.interest_update_service.exists_by_topic_within_hours(
            candidate.topic,
            self.properties.topic_update_interval_hours,
        ):
            return "頻度制限内"
        if self.interest_update_service.exists_by_search_query(candidate.search_query):
            return "既存クエリ"
        return None


def parse_interest_topic_candidates(response: str) -> list[InterestTopicCandidate]:
    try:
        items = json.loads(normalize_json_array(response))
    except json.JSONDecodeError as error:
        raise ValueError("Failed to parse interest topic candidates") from error
    return [
        InterestTopicCandidate(
            topic=str(item.get("topic", "")),
            reason=str(item.get("reason", "")),
            search_query=str(item.get("searchQuery", item.get("search_query", ""))),
            score=float(item.get("score", 0.0)),
        )
        for item in items
        if isinstance(item, dict)
    ]


def normalize_json_array(response: str | None) -> str:
    if response is None:
        return "[]"
    trimmed = response.strip()
    if not trimmed:
        return "[]"
    if trimmed.startswith("```"):
        first_newline = trimmed.find("\n")
        if first_newline < 0:
            return "[]"
        trimmed = trimmed[first_newline + 1 :].strip()
        closing_fence = trimmed.rfind("```")
        if closing_fence >= 0:
            trimmed = trimmed[:closing_fence].strip()

    array_start = trimmed.find("[")
    array_end = trimmed.rfind("]")
    if array_start >= 0 and array_end >= array_start:
        return trimmed[array_start : array_end + 1].strip()
    return trimmed


def _response_text(response: Any) -> str:
    content = getattr(response, "content", None)
    return str(response if content is None else content)


def _past_queries_section(past_queries: list[str]) -> str:
    if not past_queries:
        return ""
    lines = "\n".join(f"- {query}" for query in past_queries)
    return f"Previously used search queries. Avoid duplicates:\n{lines}"


def _row_to_interest_update(row) -> InterestUpdate:
    return InterestUpdate(
        id=int(row[0]),
        topic=str(row[1]),
        reason=str(row[2]),
        search_query=str(row[3]),
        summary=str(row[4]),
        source_urls=_split_urls(str(row[5])),
        created_at=str(row[6]),
    )


def _split_urls(source_urls: str) -> list[str]:
    if not source_urls.strip():
        return []
    return source_urls.splitlines()


def _iso_from_ms(timestamp_ms: int) -> str:
    return datetime.fromtimestamp(timestamp_ms / 1000, UTC).isoformat()


def _summarize_pages(pages: list[Any]) -> str:
    titles = [str(getattr(page, "title", "")) for page in pages[:2] if str(getattr(page, "title", "")).strip()]
    return " / ".join(titles) if titles else "関連情報を検出"
