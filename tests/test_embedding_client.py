from __future__ import annotations

import unittest

from rei.embedding_client import OpenAiEmbeddingClient
from rei.settings import Settings


class FakeEmbeddingData:
    def __init__(self, embedding):
        self.embedding = embedding


class FakeEmbeddingResponse:
    def __init__(self, embeddings):
        self.data = [FakeEmbeddingData(embedding) for embedding in embeddings]


class FakeEmbeddingsApi:
    def __init__(self):
        self.calls = []

    def create(self, *, model, input):
        self.calls.append((model, input))
        return FakeEmbeddingResponse([[1, 0], [0.5, 0.5]])


class FakeOpenAiClient:
    def __init__(self):
        self.embeddings = FakeEmbeddingsApi()


class OpenAiEmbeddingClientTest(unittest.TestCase):
    def test_embed_texts_uses_embedding_model_and_returns_float_vectors(self):
        fake_client = FakeOpenAiClient()
        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="chat-model",
            embedding_model="embedding-model",
            temperature=0.3,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        client = OpenAiEmbeddingClient(settings, openai_client=fake_client)

        embeddings = client.embed_texts(["alpha", "beta"])

        self.assertEqual([("embedding-model", ["alpha", "beta"])], fake_client.embeddings.calls)
        self.assertEqual([[1.0, 0.0], [0.5, 0.5]], embeddings)

    def test_embed_text_delegates_to_embed_texts(self):
        fake_client = FakeOpenAiClient()
        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="chat-model",
            embedding_model="embedding-model",
            temperature=0.3,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=False,
        )
        client = OpenAiEmbeddingClient(settings, openai_client=fake_client)

        self.assertEqual([1.0, 0.0], client.embed_text("alpha"))


if __name__ == "__main__":
    unittest.main()
