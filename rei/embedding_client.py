from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from rei.settings import Settings


@dataclass(frozen=True)
class OpenAiEmbeddingClient:
    settings: Settings
    openai_client: Any | None = None

    def embed_text(self, text: str) -> list[float]:
        return self.embed_texts([text])[0]

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        client = self.openai_client or _create_openai_client(self.settings)
        response = client.embeddings.create(model=self.settings.embedding_model, input=texts)
        return [[float(value) for value in item.embedding] for item in response.data]


def _create_openai_client(settings: Settings):
    try:
        from openai import OpenAI
    except ImportError as error:
        raise RuntimeError("openai is not installed. Install rei dependencies first.") from error
    return OpenAI(api_key=settings.openai_api_key, base_url=settings.openai_base_url)
