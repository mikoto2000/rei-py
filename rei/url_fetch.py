from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import urlparse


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
