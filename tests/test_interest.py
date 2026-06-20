import unittest

from rei.conversation_history import ConversationSnippet
from rei.interest import LlmInterestTopicExtractor, normalize_json_array


class FakeChatModel:
    def __init__(self, response):
        self.response = response
        self.prompts = []

    def invoke(self, prompt):
        self.prompts.append(prompt)
        return self.response


class FakeMessage:
    def __init__(self, content):
        self.content = content


class LlmInterestTopicExtractorTest(unittest.TestCase):
    def test_extract_builds_prompt_and_parses_json_response(self):
        model = FakeChatModel(
            """
            [
              {
                "topic": "Neovim setup",
                "reason": "User talked about editor setup",
                "searchQuery": "Neovim devcontainer best practices",
                "score": 0.82
              }
            ]
            """
        )
        extractor = LlmInterestTopicExtractor(model)

        topics = extractor.extract(
            [
                ConversationSnippet("c1", "vim in devcontainer", 1776384000000),
                ConversationSnippet("c2", "neovim plugins", 1776470400000),
            ],
            max_topics=3,
        )

        self.assertEqual(1, len(topics))
        self.assertEqual("Neovim setup", topics[0].topic)
        self.assertEqual("Neovim devcontainer best practices", topics[0].search_query)
        self.assertIn("Output must be a JSON array only.", model.prompts[0])
        self.assertIn("vim in devcontainer", model.prompts[0])

    def test_extract_with_past_queries_includes_past_queries_in_prompt(self):
        model = FakeChatModel("[]")
        extractor = LlmInterestTopicExtractor(model)

        extractor.extract(
            [ConversationSnippet("c1", "neovim", 1776384000000)],
            max_topics=3,
            past_queries=["Neovim devcontainer best practices", "vim plugin 2025"],
        )

        self.assertIn("Previously used search queries. Avoid duplicates:", model.prompts[0])
        self.assertIn("Neovim devcontainer best practices", model.prompts[0])
        self.assertIn("vim plugin 2025", model.prompts[0])

    def test_extract_with_empty_past_queries_omits_past_queries_section(self):
        model = FakeChatModel("[]")
        extractor = LlmInterestTopicExtractor(model)

        extractor.extract([ConversationSnippet("c1", "neovim", 1776384000000)], max_topics=3)

        self.assertNotIn("Previously used search queries. Avoid duplicates:", model.prompts[0])

    def test_extract_returns_empty_without_calling_model_when_snippets_are_empty(self):
        model = FakeChatModel("[]")
        extractor = LlmInterestTopicExtractor(model)

        self.assertEqual([], extractor.extract([], max_topics=3))
        self.assertEqual([], model.prompts)

    def test_extract_accepts_langchain_message_like_response(self):
        model = FakeChatModel(FakeMessage('[{"topic":"t","reason":"r","searchQuery":"q","score":0.7}]'))
        extractor = LlmInterestTopicExtractor(model)

        topics = extractor.extract([ConversationSnippet("c1", "message", 1776384000000)], max_topics=1)

        self.assertEqual("t", topics[0].topic)

    def test_normalize_json_array_strips_code_fence(self):
        normalized = normalize_json_array(
            """
            ```json
            [
              {"topic":"t","reason":"r","searchQuery":"q","score":0.7}
            ]
            ```
            """
        )

        self.assertTrue(normalized.startswith("["))
        self.assertTrue(normalized.endswith("]"))

    def test_normalize_json_array_extracts_array_from_decorated_text(self):
        normalized = normalize_json_array(
            """
            Here are candidates:
            [
              {"topic":"t","reason":"r","searchQuery":"q","score":0.7}
            ]
            Thanks.
            """
        )

        self.assertTrue(normalized.startswith("["))
        self.assertTrue(normalized.endswith("]"))


if __name__ == "__main__":
    unittest.main()
