from __future__ import annotations

import json
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Protocol
from urllib.parse import parse_qs, quote_plus, unquote, urlparse
from urllib.request import Request, urlopen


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


class DuckDuckGoHtmlProvider:
    def __init__(self, http_client=None):
        self.http_client = http_client or _UrlopenHttpClient()

    def search(
        self,
        provider: ProviderProperties,
        query: str,
        limit: int,
        timeout_seconds: int,
    ) -> list[WebSearchResult]:
        url = f"{provider.base_url}?q={quote_plus(query)}"
        response = self.http_client.get(
            url,
            timeout=timeout_seconds,
            headers={"Accept": "text/html", "User-Agent": "Rei/0.0.1"},
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Web search failed with status {response.status_code}: {response.text}")
        return self.parse_results(response.text, limit)

    def parse_results(self, response_body: str, limit: int) -> list[WebSearchResult]:
        parser = _DuckDuckGoHtmlParser()
        parser.feed(response_body or "")
        results = []
        for item in parser.results:
            if len(results) >= limit:
                break
            url = _extract_duckduckgo_target_url(item.url)
            if not url:
                continue
            results.append(WebSearchResult(item.title, url, item.snippet, None))
        return results


class BraveSearchProvider:
    def __init__(self, http_client=None):
        self.http_client = http_client or _UrlopenHttpClient()

    def search(
        self,
        provider: ProviderProperties,
        query: str,
        limit: int,
        timeout_seconds: int,
    ) -> list[WebSearchResult]:
        if provider.api_key is None or not provider.api_key.strip():
            raise RuntimeError("Web search API key is not configured for provider brave.")
        url = f"{provider.base_url}?q={quote_plus(query)}&count={limit}"
        response = self.http_client.get(
            url,
            timeout=timeout_seconds,
            headers={"Accept": "application/json", "X-Subscription-Token": provider.api_key},
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Web search failed with status {response.status_code}: {response.text}")
        return self.parse_results(response.text, limit)

    def parse_results(self, response_body: str, limit: int) -> list[WebSearchResult]:
        root = json.loads(response_body or "{}")
        results = root.get("web", {}).get("results", [])
        if not isinstance(results, list):
            return []
        parsed = []
        for result in results:
            if len(parsed) >= limit:
                break
            if not isinstance(result, dict):
                continue
            parsed.append(
                WebSearchResult(
                    str(result.get("title") or ""),
                    str(result.get("url") or ""),
                    str(result.get("description") or ""),
                    result.get("age"),
                )
            )
        return parsed


@dataclass
class _DuckDuckGoParsedResult:
    title: str = ""
    url: str = ""
    snippet: str = ""


class _DuckDuckGoHtmlParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.results: list[_DuckDuckGoParsedResult] = []
        self._current: _DuckDuckGoParsedResult | None = None
        self._capture: str | None = None
        self._buffer: list[str] = []

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        classes = set((attrs_dict.get("class") or "").split())
        if "result" in classes:
            self._current = _DuckDuckGoParsedResult()
            return
        if self._current is None:
            return
        if tag == "a" and "result__a" in classes:
            self._current.url = attrs_dict.get("href", "")
            self._start_capture("title")
            return
        if "result__snippet" in classes:
            self._start_capture("snippet")

    def handle_endtag(self, tag):
        if self._capture == "title" and tag == "a":
            self._current.title = _squash_text("".join(self._buffer)) if self._current else ""
            self._stop_capture()
            return
        if self._capture == "snippet" and self._current is not None and tag in {"a", "span", "div"}:
            self._current.snippet = _squash_text("".join(self._buffer))
            self._stop_capture()
        if tag == "div" and self._current is not None and self._capture is None:
            self.results.append(self._current)
            self._current = None

    def handle_data(self, data):
        if self._capture is not None:
            self._buffer.append(data)

    def _start_capture(self, target: str):
        self._capture = target
        self._buffer = []

    def _stop_capture(self):
        self._capture = None
        self._buffer = []


def _extract_duckduckgo_target_url(href: str | None) -> str:
    if href is None or not href.strip():
        return ""
    if not (
        href.startswith("//duckduckgo.com/l/")
        or href.startswith("https://duckduckgo.com/l/")
        or href.startswith("http://duckduckgo.com/l/")
    ):
        return href
    parsed = urlparse("https:" + href if href.startswith("//") else href)
    query = parse_qs(parsed.query)
    values = query.get("uddg")
    if not values:
        return href
    return unquote(values[0])


def _squash_text(value: str) -> str:
    return " ".join(value.split())


@dataclass(frozen=True)
class _HttpResponse:
    status_code: int
    text: str


class _UrlopenHttpClient:
    def get(self, url: str, *, timeout: int, headers: dict[str, str]) -> _HttpResponse:
        request = Request(url, headers=headers)
        with urlopen(request, timeout=timeout) as response:
            body = response.read().decode(response.headers.get_content_charset() or "utf-8", errors="replace")
            return _HttpResponse(response.status, body)
