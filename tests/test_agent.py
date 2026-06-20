import unittest
import inspect

from rei.agent import ReiAgent, build_agent_executor, build_langchain_tools
from rei.core_tools import CoreTools
from rei.settings import Settings


class FakeStructuredTool:
    def __init__(self, name, description, func):
        self.name = name
        self.description = description
        self.func = func

    @classmethod
    def from_function(cls, func, name, description):
        return cls(name=name, description=description, func=func)


class FakePrompt:
    messages = None

    @classmethod
    def from_messages(cls, messages):
        cls.messages = messages
        return ("prompt", messages)


class FakeMessagesPlaceholder:
    def __init__(self, variable_name, optional=False):
        self.variable_name = variable_name
        self.optional = optional


class FakeExecutor:
    def __init__(self, agent, tools, verbose=False):
        self.agent = agent
        self.tools = tools
        self.verbose = verbose
        self.calls = []

    def invoke(self, payload):
        self.calls.append(payload)
        return {"output": f"answer: {payload['input']}"}


class FakeStreamingExecutor(FakeExecutor):
    def stream(self, payload):
        self.calls.append(payload)
        yield {"output": "hello"}
        yield {"output": " "}
        yield {"output": "rei"}


class FakeThinkingStreamingExecutor(FakeExecutor):
    def stream(self, payload):
        self.calls.append(payload)
        yield {"thinking": "考え"}
        yield {"thinking": "考え中"}
        yield {"output": "答え"}


class FakeConversationHistoryRepository:
    def __init__(self):
        self.user_messages = []
        self.assistant_messages = []

    def append_user_message(self, conversation_id, content, *, timestamp_ms):
        self.user_messages.append((conversation_id, content, timestamp_ms))

    def append_assistant_message(self, conversation_id, content, *, timestamp_ms):
        self.assistant_messages.append((conversation_id, content, timestamp_ms))


class AgentTest(unittest.TestCase):
    def test_build_langchain_tools_exposes_rei_tool_names(self):
        tools = build_langchain_tools(CoreTools(), structured_tool_cls=FakeStructuredTool)

        self.assertEqual(
            [
                "executeExternalProgram",
                "rollDice",
                "today",
                "now",
                "findFile",
                "listFile",
                "grep",
                "readTextFile",
                "readPdfFile",
                "writeTextFile",
                "readBinaryFile",
                "writeBinaryFile",
                "deleteFile",
                "copyFile",
                "moveFile",
            ],
            [tool.name for tool in tools],
        )

    def test_build_langchain_tools_includes_memory_tools_when_provided(self):
        class FakeMemoryTools:
            def memory_list(self):
                pass

            def memory_search(self, query, limit=10):
                pass

            def memory_save(self, content, type="KNOWLEDGE", scope="SHORT_TERM", confidence=0.8):
                pass

            def memory_forget(self, memory_id):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            memory_tools=FakeMemoryTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("memoryList", [tool.name for tool in tools])
        self.assertIn("memorySearch", [tool.name for tool in tools])
        self.assertIn("memorySave", [tool.name for tool in tools])
        self.assertIn("memoryForget", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_task_tools_when_provided(self):
        class FakeTaskTools:
            def task_list(self):
                pass

            def task_create(self, title, dueDate, priority, tags):
                pass

            def task_update(self, id, title, dueDate, priority, tags):
                pass

            def task_complete(self, id):
                pass

            def task_update_deadline(self, id, dueDate):
                pass

            def task_delete(self, id):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            task_tools=FakeTaskTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("taskList", [tool.name for tool in tools])
        self.assertIn("taskCreate", [tool.name for tool in tools])
        self.assertIn("taskUpdate", [tool.name for tool in tools])
        self.assertIn("taskComplete", [tool.name for tool in tools])
        self.assertIn("taskUpdateDeadline", [tool.name for tool in tools])
        self.assertIn("taskDelete", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_google_calendar_tools_when_provided(self):
        class FakeGoogleCalendarTools:
            def google_calendar_list_events(self, from_, to):
                pass

            def google_calendar_list_events_for_date(self, date_):
                pass

            def google_calendar_create_event(self, summary, start, end, location, description):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            google_calendar_tools=FakeGoogleCalendarTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("googleCalendarListEvents", [tool.name for tool in tools])
        self.assertIn("googleCalendarListEventsForDate", [tool.name for tool in tools])
        self.assertIn("googleCalendarCreateEvent", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_reminder_tools_when_provided(self):
        class FakeReminderTools:
            def reminder_create(self, message, remindAt, targetAt, minutesBefore):
                pass

            def reminder_list(self):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            reminder_tools=FakeReminderTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("reminderCreate", [tool.name for tool in tools])
        self.assertIn("reminderList", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_feed_tools_when_provided(self):
        class FakeFeedTools:
            def feed_list(self):
                pass

            def feed_add(self, url, displayName):
                pass

            def feed_delete(self, id):
                pass

            def feed_update(self, id):
                pass

            def feed_summarize_briefing(self):
                pass

            def feed_summarize_item(self, itemId):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            feed_tools=FakeFeedTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("feedList", [tool.name for tool in tools])
        self.assertIn("feedAdd", [tool.name for tool in tools])
        self.assertIn("feedDelete", [tool.name for tool in tools])
        self.assertIn("feedUpdate", [tool.name for tool in tools])
        self.assertIn("feedSummarizeBriefing", [tool.name for tool in tools])
        self.assertIn("feedSummarizeItem", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_briefing_tools_when_provided(self):
        class FakeBriefingTools:
            def daily_briefing(self):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            briefing_tools=FakeBriefingTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("dailyBriefing", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_url_fetch_tools_when_provided(self):
        class FakeUrlFetchTools:
            def fetch_url_content(self, url):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            url_fetch_tools=FakeUrlFetchTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("fetchUrlContent", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_web_search_tools_when_provided(self):
        class FakeWebSearchTools:
            def web_search(self, query, limit=None):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            web_search_tools=FakeWebSearchTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("webSearch", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_vector_document_tools_when_provided(self):
        class FakeVectorDocumentTools:
            def vector_document_add(self, sources):
                pass

            def vector_document_search(self, query, topK=None, threshold=None, source=None):
                pass

            def vector_document_list(self):
                pass

            def vector_document_delete_by_doc_id(self, docId):
                pass

            def vector_document_delete_by_source(self, source):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            vector_document_tools=FakeVectorDocumentTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("vectorDocumentAdd", [tool.name for tool in tools])
        self.assertIn("vectorDocumentSearch", [tool.name for tool in tools])
        self.assertIn("vectorDocumentList", [tool.name for tool in tools])
        self.assertIn("vectorDocumentDeleteByDocId", [tool.name for tool in tools])
        self.assertIn("vectorDocumentDeleteBySource", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_search_knowledge_tools_when_provided(self):
        class FakeSearchKnowledgeTools:
            def search_knowledge(self, query, vectorTopK=None, webTopK=None, threshold=None, source=None):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            search_knowledge_tools=FakeSearchKnowledgeTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("searchKnowledge", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_sound_notification_tools_when_provided(self):
        class FakeSoundNotificationTools:
            def sound_notify(self, message):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            sound_notification_tools=FakeSoundNotificationTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("soundNotify", [tool.name for tool in tools])

    def test_build_langchain_tools_includes_bluesky_post_tools_when_provided(self):
        class FakeBlueskyPostTools:
            def bluesky_post(self, text):
                pass

        tools = build_langchain_tools(
            CoreTools(),
            bluesky_post_tools=FakeBlueskyPostTools(),
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIn("blueskyPost", [tool.name for tool in tools])

    def test_build_langchain_tools_appends_mcp_tools_when_provided(self):
        mcp_tool = FakeStructuredTool(name="mcpFilesystemRead", description="Read through MCP", func=lambda: None)

        tools = build_langchain_tools(
            CoreTools(),
            mcp_tools=[mcp_tool],
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIs(mcp_tool, tools[-1])

    def test_core_tool_schema_argument_names_match_java_tools(self):
        tools = build_langchain_tools(CoreTools(), structured_tool_cls=FakeStructuredTool)
        by_name = {tool.name: tool for tool in tools}

        self.assertEqual(["fileName"], list(inspect.signature(by_name["findFile"].func).parameters))
        self.assertEqual(["baseDir"], list(inspect.signature(by_name["listFile"].func).parameters))
        self.assertEqual(["pattern", "baseDir"], list(inspect.signature(by_name["grep"].func).parameters))
        self.assertEqual(["pathStr"], list(inspect.signature(by_name["readTextFile"].func).parameters))
        self.assertEqual(["sourcePath", "destPath", "overwrite"], list(inspect.signature(by_name["copyFile"].func).parameters))

    def test_build_agent_executor_wires_openai_compatible_model_prompt_and_tools(self):
        settings = Settings(
            openai_base_url="https://example.test/v1",
            openai_api_key="secret",
            chat_model="gpt-test",
            temperature=0.7,
            chat_memory_max_messages=10,
            chat_memory_initialize_schema="always",
            memory_enabled=True,
        )
        created_models = []
        created_agents = []

        def chat_model_factory(**kwargs):
            created_models.append(kwargs)
            return ("llm", kwargs)

        def agent_factory(llm, tools, prompt):
            created_agents.append((llm, tools, prompt))
            return ("agent", llm, prompt)

        executor = build_agent_executor(
            settings,
            "system prompt",
            core_tools=CoreTools(),
            chat_model_factory=chat_model_factory,
            prompt_cls=FakePrompt,
            messages_placeholder_cls=FakeMessagesPlaceholder,
            agent_factory=agent_factory,
            executor_cls=FakeExecutor,
            structured_tool_cls=FakeStructuredTool,
        )

        self.assertIsInstance(executor, FakeExecutor)
        self.assertEqual(
            {
                "base_url": "https://example.test/v1",
                "api_key": "secret",
                "model": "gpt-test",
                "temperature": 0.7,
                "streaming": True,
            },
            created_models[0],
        )
        self.assertEqual("system prompt", FakePrompt.messages[0][1])
        self.assertEqual("chat_history", FakePrompt.messages[1].variable_name)
        self.assertEqual("agent_scratchpad", FakePrompt.messages[3].variable_name)
        self.assertEqual(15, len(created_agents[0][1]))

    def test_rei_agent_invokes_executor_with_chat_history_and_trims_it(self):
        executor = FakeExecutor(agent="agent", tools=[])
        agent = ReiAgent(executor=executor, max_messages=2)

        self.assertEqual("answer: first", agent.chat("first"))
        self.assertEqual("answer: second", agent.chat("second"))

        self.assertEqual([], executor.calls[0]["chat_history"])
        self.assertEqual(
            [{"role": "human", "content": "first"}, {"role": "ai", "content": "answer: first"}],
            executor.calls[1]["chat_history"],
        )
        self.assertEqual(
            [{"role": "human", "content": "second"}, {"role": "ai", "content": "answer: second"}],
            agent.chat_history,
        )

    def test_rei_agent_persists_chat_history_to_repository(self):
        executor = FakeExecutor(agent="agent", tools=[])
        repository = FakeConversationHistoryRepository()
        timestamps = iter([1000, 1001])
        agent = ReiAgent(
            executor=executor,
            max_messages=4,
            conversation_id="conversation-1",
            conversation_history_repository=repository,
            timestamp_ms_factory=lambda: next(timestamps),
        )

        self.assertEqual("answer: hello", agent.chat("hello"))

        self.assertEqual([("conversation-1", "hello", 1000)], repository.user_messages)
        self.assertEqual([("conversation-1", "answer: hello", 1001)], repository.assistant_messages)

    def test_rei_agent_streams_chunks_and_persists_combined_answer(self):
        executor = FakeStreamingExecutor(agent="agent", tools=[])
        agent = ReiAgent(executor=executor, max_messages=4)

        self.assertEqual(["hello", " ", "rei"], list(agent.stream_chat("hello")))

        self.assertEqual([], executor.calls[0]["chat_history"])
        self.assertEqual(
            [{"role": "human", "content": "hello"}, {"role": "ai", "content": "hello rei"}],
            agent.chat_history,
        )

    def test_rei_agent_streams_thinking_delta_events(self):
        executor = FakeThinkingStreamingExecutor(agent="agent", tools=[])
        agent = ReiAgent(executor=executor, max_messages=4)

        events = [(event.kind, event.text) for event in agent.stream_chat_events("hello")]

        self.assertEqual([("thinking", "考え"), ("thinking", "中"), ("answer", "答え")], events)
        self.assertEqual(
            [{"role": "human", "content": "hello"}, {"role": "ai", "content": "答え"}],
            agent.chat_history,
        )


if __name__ == "__main__":
    unittest.main()
