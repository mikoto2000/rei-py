from __future__ import annotations

import mimetypes
import re
from dataclasses import dataclass
from pathlib import Path


FILE_TOKEN_PATTERN = re.compile(r"(?<!\\)`@file:([^`]+)`")
ESCAPED_TOKEN_PATTERN = re.compile(r"\\(`@file:[^`]+`|`@clipboard`)")


@dataclass(frozen=True)
class Attachment:
    mime_type: str
    data: bytes
    source: str


@dataclass(frozen=True)
class ResolvedPrompt:
    prompt: str
    attachments: list[Attachment]
    warnings: list[str]

    def to_prompt_text(self) -> str:
        text_parts = [self.prompt]
        text_attachments = [
            attachment for attachment in self.attachments if attachment.mime_type.startswith("text/")
        ]
        if text_attachments:
            text_parts.append("\n\n添付ファイル:")
            for attachment in text_attachments:
                text_parts.append(f"\n--- {attachment.source} ---\n{attachment.data.decode('utf-8', errors='replace')}")
        return "".join(text_parts)


class InlineAttachmentResolver:
    def resolve(self, input_text: str | None) -> ResolvedPrompt:
        if not input_text:
            return ResolvedPrompt("", [], [])

        warnings: list[str] = []
        attachments: list[Attachment] = []

        for match in FILE_TOKEN_PATTERN.finditer(input_text):
            path_text = match.group(1)
            path = Path(path_text)
            if not path.exists():
                warnings.append(f"[warn] 添付ファイルが存在しません: {path_text}")
                continue
            if not path.is_file():
                warnings.append(f"[warn] 添付ファイルを読み取れませんでした: {path_text} (not a file)")
                continue
            try:
                attachments.append(
                    Attachment(
                        mime_type=self._detect_mime_type(path),
                        data=path.read_bytes(),
                        source=path_text,
                    )
                )
            except OSError as error:
                message = str(error) or error.__class__.__name__
                warnings.append(f"[warn] 添付ファイルを読み取れませんでした: {path_text} ({message})")

        normalized = ESCAPED_TOKEN_PATTERN.sub(r"\1", input_text)
        return ResolvedPrompt(normalized, attachments, warnings)

    def _detect_mime_type(self, path: Path) -> str:
        detected, _ = mimetypes.guess_type(path)
        return detected or "application/octet-stream"
