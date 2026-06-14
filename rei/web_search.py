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
class WebSearchPage:
    title: str
    url: str
    snippet: str
    published_at: str | None
    content: str


@dataclass(frozen=True)
class WebSearchContext:
    primary_results: list[WebSearchPage]
    secondary_results: list[WebSearchPage]

    @staticmethod
    def primary_only(primary_results: list[WebSearchPage]) -> "WebSearchContext":
        return WebSearchContext(primary_results, [])

    def all_results(self) -> list[WebSearchPage]:
        return [*self.primary_results, *self.secondary_results]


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


class WebSearchService:
    def __init__(self, properties: WebSearchProperties, providers: dict[str, WebSearchProvider] | None = None):
        self.properties = properties
        self.providers = providers or {
            "duckduckgo": DuckDuckGoHtmlProvider(),
            "brave": BraveSearchProvider(),
        }

    def search(self, query: str, limit: int | None) -> list[WebSearchResult]:
        if not self.properties.enabled:
            raise RuntimeError("Web search is disabled. Set REI_WEB_SEARCH_ENABLED=true to enable it.")
        requested_limit = self.properties.max_results if limit is None else limit
        clamped_limit = max(1, min(requested_limit, self.properties.max_results))
        results_by_url: dict[str, WebSearchResult] = {}
        first_error: Exception | None = None

        for provider_properties in self.configured_providers():
            try:
                provider_name = provider_properties.name.strip().lower()
                provider = self.providers.get(provider_name)
                if provider is None:
                    raise RuntimeError(f"Unsupported web search provider: {provider_properties.name}")
                for result in provider.search(provider_properties, query, clamped_limit, self.properties.timeout_seconds):
                    if result.url not in results_by_url:
                        results_by_url[result.url] = result
            except Exception as error:
                if first_error is None:
                    first_error = error

        if results_by_url:
            return list(results_by_url.values())
        if first_error is not None:
            raise first_error
        return []

    def configured_providers(self) -> list[ProviderProperties]:
        providers = [
            provider
            for provider in (self.properties.providers or [])
            if provider is not None and provider.name is not None and provider.name.strip()
        ]
        if not providers:
            raise RuntimeError(f"No web search providers are configured. enabled={self.properties.enabled}, rawProviders={self.properties.providers}")
        return providers


@dataclass(frozen=True)
class WebSearchTools:
    web_search_service: WebSearchService

    def web_search(self, query: str, limit: int | None = None):
        return self.web_search_service.search(query, limit)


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


class WebPageExtractor:
    MAX_CONTENT_LENGTH = 2000

    def extract(self, result: WebSearchResult, html: str) -> WebSearchPage:
        parser = _ReadableHtmlParser()
        parser.feed(html or "")
        title = parser.title.strip() or result.title
        published_at = _first_non_blank(
            parser.meta.get("article:published_time"),
            parser.meta.get("article:modified_time"),
            parser.meta.get("og:updated_time"),
            parser.time_datetime,
            result.published_at,
        )
        content = _squash_text(" ".join(parser.body_text))
        if not content:
            content = _squash_text(result.snippet)
        if len(content) > self.MAX_CONTENT_LENGTH:
            content = content[: self.MAX_CONTENT_LENGTH]
        return WebSearchPage(title, result.url, result.snippet, published_at, content)


class WebPageFetcher:
    def __init__(self, properties: WebSearchProperties, extractor: WebPageExtractor, http_client=None):
        self.properties = properties
        self.extractor = extractor
        self.http_client = http_client or _UrlopenHttpClient()

    def fetch(self, result: WebSearchResult) -> WebSearchPage:
        response = self.http_client.get(
            result.url,
            timeout=self.properties.timeout_seconds,
            headers={"Accept": "text/html,application/xhtml+xml"},
        )
        if response.status_code >= 400:
            raise RuntimeError(f"Web page fetch failed with status {response.status_code}: {result.url}")
        return self.extractor.extract(result, response.text)


class WebSearchAggregator:
    def aggregate(self, pages: list[WebSearchPage], limit: int) -> WebSearchContext:
        ranked = sorted(pages, key=lambda page: (-_score_page(page), page.url))[: max(1, limit)]
        primary = [page for page in ranked if _is_primary_page(page)]
        secondary = [page for page in ranked if not _is_primary_page(page)]
        return WebSearchContext(primary, secondary)


class WebSearchQueryPlanner:
    def plan(self, query: str | None) -> list[str]:
        trimmed = "" if query is None else query.strip()
        if not trimmed:
            return []
        queries = []
        for value in [trimmed, f"{trimmed} official", f"{trimmed} latest"]:
            if value not in queries:
                queries.append(value)
        return queries


class WebSearchOrchestrator:
    def __init__(
        self,
        web_search_service,
        web_page_fetcher: WebPageFetcher,
        web_search_query_planner: WebSearchQueryPlanner,
        web_search_aggregator: WebSearchAggregator,
    ):
        self.web_search_service = web_search_service
        self.web_page_fetcher = web_page_fetcher
        self.web_search_query_planner = web_search_query_planner
        self.web_search_aggregator = web_search_aggregator

    def search(self, query: str, limit: int | None) -> WebSearchContext:
        results_by_url: dict[str, WebSearchResult] = {}
        for planned_query in self.web_search_query_planner.plan(query):
            for result in self.web_search_service.search(planned_query, limit):
                if result.url not in results_by_url:
                    results_by_url[result.url] = result
        pages = [self._fetch_page(result) for result in results_by_url.values()]
        return self.web_search_aggregator.aggregate(pages, len(pages) if limit is None else limit)

    def _fetch_page(self, result: WebSearchResult) -> WebSearchPage:
        try:
            return self.web_page_fetcher.fetch(result)
        except RuntimeError:
            return WebSearchPage(result.title, result.url, result.snippet, result.published_at, result.snippet)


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


class _ReadableHtmlParser(HTMLParser):
    _IGNORED_TAGS = {"script", "style", "noscript", "header", "footer", "nav", "aside", "form"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.meta: dict[str, str] = {}
        self.time_datetime: str | None = None
        self.body_text: list[str] = []
        self._tag_stack: list[str] = []
        self._capture_title = False
        self._in_body = False
        self._ignore_depth = 0

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        self._tag_stack.append(tag)
        if tag in self._IGNORED_TAGS:
            self._ignore_depth += 1
        if tag == "title":
            self._capture_title = True
        if tag == "body":
            self._in_body = True
        if tag == "meta":
            key = attrs_dict.get("property") or attrs_dict.get("name")
            content = attrs_dict.get("content")
            if key and content and key not in self.meta:
                self.meta[key] = content
        if tag == "time" and attrs_dict.get("datetime") and self.time_datetime is None:
            self.time_datetime = attrs_dict["datetime"].strip() or None

    def handle_endtag(self, tag):
        if tag == "title":
            self._capture_title = False
        if tag == "body":
            self._in_body = False
        if tag in self._IGNORED_TAGS and self._ignore_depth > 0:
            self._ignore_depth -= 1
        if self._tag_stack:
            self._tag_stack.pop()

    def handle_data(self, data):
        if self._capture_title:
            self.title += data
            return
        if self._in_body and self._ignore_depth == 0:
            self.body_text.append(data)


def _first_non_blank(*values: str | None) -> str | None:
    for value in values:
        if value is not None and value.strip():
            return value
    return None


def _is_primary_page(page: WebSearchPage) -> bool:
    return _is_official_host(page.url) or (_has_published_at(page) and _content_length(page) >= 80)


def _score_page(page: WebSearchPage) -> float:
    score = 0.0
    if _is_official_host(page.url):
        score += 3.0
    if _has_published_at(page):
        score += 1.0
    score += min(_content_length(page), 500) / 500.0
    return score


def _has_published_at(page: WebSearchPage) -> bool:
    return page.published_at is not None and bool(page.published_at.strip())


def _content_length(page: WebSearchPage) -> int:
    return len((page.content or "").strip())


def _is_official_host(url: str) -> bool:
    host = urlparse(url).hostname
    if host is None:
        return False
    lower = host.lower()
    return (
        lower.startswith("docs.")
        or lower.startswith("developer.")
        or lower.startswith("developers.")
        or lower.startswith("api.")
        or ".gov" in lower
        or ".edu" in lower
    )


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
