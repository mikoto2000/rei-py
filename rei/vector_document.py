from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class OverlappingTokenTextSplitter:
    chunk_size: int
    chunk_overlap: int

    def __post_init__(self):
        if self.chunk_size <= 0:
            raise ValueError("chunkSize must be greater than zero")
        if self.chunk_overlap < 0:
            raise ValueError("chunkOverlap must be zero or greater")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunkOverlap must be smaller than chunkSize")

    def split_text(self, text: str | None) -> list[str]:
        if text is None or not text.strip():
            return []
        tokens = text.split()
        if not tokens:
            return []
        chunks = []
        step = max(1, self.chunk_size - self.chunk_overlap)
        for start in range(0, len(tokens), step):
            chunk = " ".join(tokens[start : start + self.chunk_size]).strip()
            if chunk:
                chunks.append(chunk)
            if start + self.chunk_size >= len(tokens):
                break
        return chunks
