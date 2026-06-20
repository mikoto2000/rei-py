from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from rei.conversation_history import ConversationSnippet


@dataclass(frozen=True)
class InterestTopicCandidate:
    topic: str
    reason: str
    search_query: str
    score: float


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
