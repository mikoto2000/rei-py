from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol


@dataclass(frozen=True)
class WebSearchResult:
    title: str
    url: str
    snippet: str
    published_at: str | None


@dataclass(frozen=True)
class ProviderProperties:
    name: str
    base_url: str
    api_key: str = ""


@dataclass(frozen=True)
class WebSearchProperties:
    enabled: bool = False
    timeout_seconds: int = 10
    max_results: int = 5
    providers: list[ProviderProperties] = field(
        default_factory=lambda: [ProviderProperties("duckduckgo", "https://html.duckduckgo.com/html/")]
    )


class WebSearchProvider(Protocol):
    def search(self, provider: ProviderProperties, query: str, limit: int, timeout_seconds: int) -> list[WebSearchResult]:
        raise NotImplementedError
