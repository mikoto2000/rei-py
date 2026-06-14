from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from urllib.parse import urlparse
from urllib.request import Request, urlopen


@dataclass(frozen=True)
class UrlContentFetchResult:
    success: bool
    content: str | None
    error_type: str | None
    error_message: str | None
    status_code: int | None

    @staticmethod
    def success_result(content: str) -> "UrlContentFetchResult":
        return UrlContentFetchResult(True, content, None, None, None)

    @staticmethod
    def failure(error_type: str, error_message: str, status_code: int | None = None) -> "UrlContentFetchResult":
        return UrlContentFetchResult(False, None, error_type, error_message, status_code)


class UrlValidator:
    def validate(self, url: str | None) -> UrlContentFetchResult:
        if url is None or not url.strip():
            return UrlContentFetchResult.failure("INPUT_ERROR", "URL must not be blank")
        if any(char.isspace() for char in url):
            return UrlContentFetchResult.failure("INPUT_ERROR", "URL format is invalid")
        try:
            parsed = urlparse(url)
        except ValueError:
            return UrlContentFetchResult.failure("INPUT_ERROR", "URL format is invalid")
        if parsed.scheme.lower() not in {"http", "https"}:
            return UrlContentFetchResult.failure("INPUT_ERROR", "URL scheme must be http or https")
        if not parsed.netloc:
            return UrlContentFetchResult.failure("INPUT_ERROR", "URL format is invalid")
        return UrlContentFetchResult.success_result(url)


class UrlContentFetchService:
    DEFAULT_TIMEOUT_SECONDS = 30
    ACCEPT_HEADER = "text/plain,text/html,application/xhtml+xml,application/json"

    def __init__(self, url_validator: UrlValidator, http_client: Any | None = None):
        self.url_validator = url_validator
        self.http_client = http_client or _UrllibHttpClient()

    def fetch(self, url: str | None) -> UrlContentFetchResult:
        validation = self.url_validator.validate(url)
        if not validation.success:
            return validation

        try:
            response = self.http_client.get(
                url,
                timeout=self.DEFAULT_TIMEOUT_SECONDS,
                headers={"Accept": self.ACCEPT_HEADER},
            )
            status_code = int(getattr(response, "status_code"))
            if status_code >= 400:
                return UrlContentFetchResult.failure(
                    "HTTP_ERROR",
                    f"HTTP request failed with status: {status_code}",
                    status_code,
                )
            body = getattr(response, "text")
            if body is None:
                return UrlContentFetchResult.failure("EXTRACTION_ERROR", "Response body is empty")
            return UrlContentFetchResult.success_result(body)
        except KeyboardInterrupt:
            return UrlContentFetchResult.failure("NETWORK_ERROR", "Request interrupted")
        except OSError as error:
            return UrlContentFetchResult.failure("NETWORK_ERROR", f"Network error: {error}")
        except Exception as error:
            return UrlContentFetchResult.failure("EXTRACTION_ERROR", f"Failed to fetch URL content: {error}")


@dataclass(frozen=True)
class UrlContentFetchTools:
    url_content_fetch_service: Any

    def fetch_url_content(self, url: str):
        return self.url_content_fetch_service.fetch(url)


@dataclass(frozen=True)
class _HttpResponse:
    status_code: int
    text: str | None


class _UrllibHttpClient:
    def get(self, url: str, *, timeout: int, headers: dict[str, str]) -> _HttpResponse:
        request = Request(url, headers=headers)
        with urlopen(request, timeout=timeout) as response:
            body = response.read().decode(response.headers.get_content_charset() or "utf-8", errors="replace")
            return _HttpResponse(response.status, body)
