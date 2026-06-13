from __future__ import annotations

import re


class SensitiveInfoDetector:
    _patterns = [
        ("EMAIL", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
        ("PHONE_JP", re.compile(r"(?:0\d{1,4}-?\d{1,4}-?\d{3,4})")),
        ("PHONE_INTL", re.compile(r"\+\d{1,3}[\s-]?\d{2,4}[\s-]?\d{2,4}[\s-]?\d{2,4}")),
        ("SECRET_KEY", re.compile(r"(password|passwd|secret|token|apikey|api_key)\s*[:=]\s*\S+", re.IGNORECASE)),
        ("PEM", re.compile(r"-----BEGIN (?:CERTIFICATE|[A-Z ]*PRIVATE KEY)-----")),
    ]

    def contains_sensitive_info(self, content: str | None) -> bool:
        return bool(self.detect_patterns(content))

    def detect_patterns(self, content: str | None) -> list[str]:
        value = "" if content is None else content
        return [name for name, pattern in self._patterns if pattern.search(value)]
