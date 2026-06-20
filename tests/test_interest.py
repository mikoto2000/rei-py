import unittest

from rei.conversation_history import ConversationSnippet
from rei.interest import (
    ConversationInterestService,
    InterestProperties,
    InterestTopicCandidate,
    InterestUpdateService,
    InterestDiscoveryJob,
    LlmInterestTopicExtractor,
    normalize_json_array,
)
from rei.search_knowledge import SearchKnowledgeResult
from rei.web_search import WebSearchContext, WebSearchPage
from tests.database_fixtures import temporary_sqlite_database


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


class FakeHistoryService:
    def __init__(self, snippets):
        self.snippets = snippets
        self.calls = []

    def find_recent_user_messages(self, *, lookback_days, limit):
        self.calls.append((lookback_days, limit))
        return self.snippets


class FakeTopicExtractor:
    def __init__(self, candidates):
        self.candidates = candidates
        self.calls = []

    def extract(self, snippets, *, max_topics, past_queries=None):
        self.calls.append((snippets, max_topics, past_queries or []))
        return self.candidates


class FakeConversationInterestService:
    def __init__(self, candidates=None, fallback_candidates=None):
        self.candidates = candidates or []
        self.fallback_candidates = fallback_candidates or []
        self.discover_calls = []
        self.fallback_calls = []

    def discover_candidates(self, past_queries=None):
        self.discover_calls.append(past_queries or [])
        return self.candidates

    def discover_fallback_candidates(self, past_queries=None):
        self.fallback_calls.append(past_queries or [])
        return self.fallback_candidates


class FakeSearchKnowledgeService:
    def __init__(self, results_by_query):
        self.results_by_query = results_by_query
        self.calls = []

    def search(self, query, vector_top_k, web_top_k, threshold, source):
        self.calls.append((query, vector_top_k, web_top_k, threshold, source))
        result = self.results_by_query[query]
        if isinstance(result, Exception):
            raise result
        return result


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


class ConversationInterestServiceTest(unittest.TestCase):
    def test_discover_candidates_passes_properties_and_past_queries_to_extractor(self):
        snippets = [ConversationSnippet("c1", "neovim の話", 1776384000000)]
        history = FakeHistoryService(snippets)
        extractor = FakeTopicExtractor([])
        properties = InterestProperties(lookback_days=14, message_limit=20, max_topics=3)
        service = ConversationInterestService(history, extractor, properties)

        service.discover_candidates(["old query 1", "old query 2"])

        self.assertEqual([(14, 20)], history.calls)
        self.assertEqual([(snippets, 3, ["old query 1", "old query 2"])], extractor.calls)

    def test_discover_candidates_filters_by_min_score_and_limits(self):
        candidates = [
            InterestTopicCandidate("A", "reason", "query-a", 0.9),
            InterestTopicCandidate("B", "reason", "query-b", 0.4),
            InterestTopicCandidate("C", "reason", "query-c", 0.8),
        ]
        service = ConversationInterestService(
            FakeHistoryService([ConversationSnippet("c1", "message", 1776384000000)]),
            FakeTopicExtractor(candidates),
            InterestProperties(max_topics=1, min_score=0.6),
        )

        discovered = service.discover_candidates([])

        self.assertEqual(["A"], [candidate.topic for candidate in discovered])

    def test_discover_fallback_candidates_broadens_max_topics_and_threshold(self):
        broad = InterestTopicCandidate("topic", "reason", "query", 0.45)
        extractor = FakeTopicExtractor([broad])
        service = ConversationInterestService(
            FakeHistoryService([ConversationSnippet("c1", "message", 1776384000000)]),
            extractor,
            InterestProperties(max_topics=3, min_score=0.6),
        )

        discovered = service.discover_fallback_candidates(["old query"])

        self.assertEqual([broad], discovered)
        self.assertEqual(6, extractor.calls[0][1])
        self.assertEqual(["old query"], extractor.calls[0][2])


class InterestUpdateServiceTest(unittest.TestCase):
    def test_save_and_list_recent_round_trips_interest_update(self):
        with temporary_sqlite_database() as database:
            service = InterestUpdateService(database.factory, now_ms=lambda: 1776384000000)

            update = service.save("Neovim", "reason", "query", "summary", ["https://example.com"])
            recent = service.list_recent(24)

        self.assertEqual("Neovim", update.topic)
        self.assertEqual(1, update.id)
        self.assertEqual([update], recent)
        self.assertEqual(["https://example.com"], recent[0].source_urls)

    def test_exists_by_search_query(self):
        with temporary_sqlite_database() as database:
            service = InterestUpdateService(database.factory, now_ms=lambda: 1776384000000)
            service.save("Neovim", "reason", "query", "summary", [])

            self.assertTrue(service.exists_by_search_query("query"))
            self.assertFalse(service.exists_by_search_query("other"))

    def test_exists_by_topic_within_hours_uses_created_at_cutoff(self):
        with temporary_sqlite_database() as database:
            service = InterestUpdateService(database.factory, now_ms=lambda: 1776384000000)
            service.save_with_created_at("Neovim", "reason", "recent", "summary", [], 1776384000000 - 60 * 60 * 1000)
            service.save_with_created_at("Vim", "reason", "old", "summary", [], 1776384000000 - 3 * 60 * 60 * 1000)

            self.assertTrue(service.exists_by_topic_within_hours("Neovim", 2))
            self.assertFalse(service.exists_by_topic_within_hours("Vim", 2))

    def test_list_recent_search_queries_filters_by_days(self):
        with temporary_sqlite_database() as database:
            service = InterestUpdateService(database.factory, now_ms=lambda: 1776384000000)
            service.save_with_created_at("A", "reason", "within", "summary", [], 1776384000000 - 24 * 60 * 60 * 1000)
            service.save_with_created_at("B", "reason", "outside", "summary", [], 1776384000000 - 10 * 24 * 60 * 60 * 1000)

            self.assertEqual(["within"], service.list_recent_search_queries(7))


class InterestDiscoveryJobTest(unittest.TestCase):
    def test_run_saves_search_results_as_interest_updates_when_enabled(self):
        page = WebSearchPage("Neovim docs", "https://example.com/nvim", "snippet", "2026-04-18", "content")
        with temporary_sqlite_database() as database:
            updates = InterestUpdateService(database.factory, now_ms=lambda: 1776384000000)
            conversation = FakeConversationInterestService(
                [InterestTopicCandidate("Neovim 開発環境", "繰り返し話題", "neovim query", 0.82)]
            )
            search = FakeSearchKnowledgeService(
                {
                    "neovim query": SearchKnowledgeResult(
                        "neovim query",
                        [],
                        WebSearchContext.primary_only([page]),
                    )
                }
            )
            job = InterestDiscoveryJob(conversation, search, updates, InterestProperties(enabled=True))

            saved = job.run()

        self.assertEqual(1, len(saved))
        self.assertEqual("Neovim 開発環境", saved[0].topic)
        self.assertEqual(["https://example.com/nvim"], saved[0].source_urls)
        self.assertEqual([("neovim query", 3, 5, None, None)], search.calls)

    def test_run_returns_empty_when_disabled(self):
        conversation = FakeConversationInterestService([InterestTopicCandidate("topic", "reason", "query", 0.9)])
        search = FakeSearchKnowledgeService({})

        saved = InterestDiscoveryJob(conversation, search, None, InterestProperties(enabled=False)).run()

        self.assertEqual([], saved)
        self.assertEqual([], conversation.discover_calls)

    def test_discover_now_passes_past_queries_to_discover_candidates(self):
        with temporary_sqlite_database() as database:
            updates = InterestUpdateService(database.factory, now_ms=lambda: 1776384000000)
            updates.save_with_created_at("Topic A", "reason", "past-query-1", "summary", [], 1776384000000)
            conversation = FakeConversationInterestService([])
            job = InterestDiscoveryJob(conversation, FakeSearchKnowledgeService({}), updates, InterestProperties())

            job.discover_now()

        self.assertEqual([["past-query-1"]], conversation.discover_calls)

    def test_discover_now_skips_topic_within_frequency_limit(self):
        with temporary_sqlite_database() as database:
            updates = InterestUpdateService(database.factory, now_ms=lambda: 1776384000000)
            updates.save_with_created_at("Neovim", "reason", "existing", "summary", [], 1776384000000 - 60 * 60 * 1000)
            conversation = FakeConversationInterestService([InterestTopicCandidate("Neovim", "reason", "new", 0.9)])
            search = FakeSearchKnowledgeService({})
            job = InterestDiscoveryJob(conversation, search, updates, InterestProperties())

            saved = job.discover_now()

        self.assertEqual([], saved)
        self.assertEqual([], search.calls)

    def test_discover_now_uses_fallback_when_initial_candidates_have_no_results(self):
        fallback_page = WebSearchPage("Fallback", "https://example.com/fallback", "snippet", None, "content")
        conversation = FakeConversationInterestService(
            [InterestTopicCandidate("Candidate A", "reason", "query-a", 0.8)],
            [InterestTopicCandidate("Candidate B", "reason", "query-b", 0.45)],
        )
        search = FakeSearchKnowledgeService(
            {
                "query-a": SearchKnowledgeResult("query-a", [], WebSearchContext.primary_only([])),
                "query-b": SearchKnowledgeResult("query-b", [], WebSearchContext.primary_only([fallback_page])),
            }
        )
        with temporary_sqlite_database() as database:
            updates = InterestUpdateService(database.factory, now_ms=lambda: 1776384000000)
            job = InterestDiscoveryJob(conversation, search, updates, InterestProperties())

            saved = job.discover_now()

        self.assertEqual(["Candidate B"], [update.topic for update in saved])
        self.assertEqual([[]], conversation.fallback_calls)


if __name__ == "__main__":
    unittest.main()
