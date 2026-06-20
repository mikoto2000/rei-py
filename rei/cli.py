from __future__ import annotations

import argparse
import sys
import urllib.error
import urllib.request
from collections.abc import Callable, Sequence
from typing import TextIO

from rei.agent import ReiAgent, build_agent_executor
from rei.bluesky import (
    BlueskyApiClient,
    BlueskyPostService,
    BlueskyPostTools,
    BlueskyProperties,
    BlueskyReplyConversationRepository,
)
from rei.bsky_commands import register_bsky_commands
from rei.briefing_commands import register_briefing_commands
from rei.briefing_narrators import AiBriefingNarrator
from rei.briefing_service import BriefingService
from rei.briefing_tools import BriefingTools
from rei.chat_commands import ModelHolder, OpenAiCompatibleModelsService, OpenAiModelsClient, register_chat_commands
from rei.commands import CommandRegistry
from rei.config_command import ExternalConfigFileService, register_config_commands
from rei.conversation_history import ConversationHistoryRepository, ConversationHistoryService
from rei.database import SqliteConnectionFactory
from rei.embed_commands import register_embed_commands
from rei.embedding_client import OpenAiEmbeddingClient
from rei.feed_article_page_fetcher import DefaultFeedArticlePageFetcher
from rei.feed_commands import register_feed_commands
from rei.feed_fetcher import FeedFetcher
from rei.feed_models import FeedHttpResponse, FeedProperties
from rei.feed_service import FeedService
from rei.feed_summary_service import FeedSummaryService
from rei.feed_tools import FeedTools
from rei.feed_update_service import FeedUpdateService
from rei.google_calendar import GoogleCalendarService
from rei.google_calendar_tools import GoogleCalendarTools
from rei.interest import (
    ConversationInterestService,
    InterestDiscoveryJob,
    InterestProperties,
    InterestUpdateService,
    LlmInterestTopicExtractor,
)
from rei.interest_commands import register_interest_commands
from rei.memory_commands import register_memory_commands
from rei.memory_conflict_resolver import MemoryConflictResolver
from rei.memory_consolidator import MemoryConsolidatorService
from rei.memory_exporter import MemoryExporter
from rei.memory_service import MemoryService
from rei.memory_tools import MemoryTools
from rei.paths import ReiPaths
from rei.reminder_commands import register_reminder_commands
from rei.reminder_service import ReminderService
from rei.reminder_tools import ReminderTools
from rei.sensitive_info_detector import SensitiveInfoDetector
from rei.schedule_commands import register_schedule_commands
from rei.settings import Settings, load_system_prompt
from rei.shell import Shell
from rei.sound_notification import (
    ChatResponseNarrator,
    SoundNotificationProperties,
    SoundNotificationService,
    SoundNotificationTools,
)
from rei.search_commands import register_search_commands
from rei.search_knowledge import SearchKnowledgeService, SearchKnowledgeTools
from rei.task_commands import register_task_commands
from rei.task_service import TaskService
from rei.task_tools import TaskTools
from rei.url_fetch import UrlContentFetchService, UrlContentFetchTools, UrlValidator
from rei.vector_document_tools import VectorDocumentTools
from rei.web_search import (
    WebPageFetcher,
    WebPageExtractor,
    WebSearchAggregator,
    WebSearchOrchestrator,
    WebSearchProperties,
    WebSearchQueryPlanner,
    WebSearchService,
    WebSearchTools,
)
from rei.vector_document import (
    OverlappingTokenTextSplitter,
    SqliteVectorStore,
    VectorDocumentService,
    VectorDocumentSimilarityAdapter,
)


class _ArgumentParser(argparse.ArgumentParser):
    def __init__(self, *args, stderr: TextIO = sys.stderr, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._stderr = stderr

    def _print_message(self, message, file=None):
        super()._print_message(message, self._stderr)


def create_agent(
    *,
    settings: Settings | None = None,
    paths: ReiPaths | None = None,
    executor_factory: Callable[[Settings, str], object] = build_agent_executor,
    system_prompt_loader: Callable[[], str] = load_system_prompt,
) -> ReiAgent:
    resolved_settings = settings or Settings.from_env()
    resolved_paths = paths or ReiPaths()
    repository = None
    chat_history = []
    memory_tools = None
    if resolved_settings.memory_enabled:
        repository = ConversationHistoryRepository(SqliteConnectionFactory(resolved_paths.memory_db_path()))
        if resolved_settings.chat_memory_initialize_schema == "always":
            repository.initialize_schema()
        chat_history = repository.find_recent_chat_history(limit=resolved_settings.chat_memory_max_messages)
        memory_service = MemoryService(SqliteConnectionFactory(resolved_paths.memory_consolidation_db_path()))
        memory_service.initialize_schema()
        memory_tools = MemoryTools(memory_service)
    task_tools = TaskTools(TaskService())
    google_calendar_tools = GoogleCalendarTools(
        GoogleCalendarService(resolved_settings, _DisabledGoogleCalendarClient())
    )
    reminder_service = ReminderService(SqliteConnectionFactory(resolved_paths.reminder_db_path()))
    reminder_service.initialize_schema()
    reminder_tools = ReminderTools(reminder_service)
    feed_service = FeedService(SqliteConnectionFactory(resolved_paths.feed_db_path()))
    feed_service.initialize_schema()
    feed_update_service = FeedUpdateService(feed_service, FeedFetcher(_fetch_feed_http_response))
    feed_summary_service = FeedSummaryService(
        feed_service,
        page_fetcher=DefaultFeedArticlePageFetcher(_DisabledWebPageFetcher()).fetch,
        summary_generator=_AgentSummaryGeneratorPlaceholder(),
        feed_properties=FeedProperties(),
    )
    feed_tools = FeedTools(feed_service, feed_update_service, feed_summary_service)
    briefing_memory_service = None
    if resolved_settings.memory_enabled:
        briefing_memory_service = MemoryService(SqliteConnectionFactory(resolved_paths.memory_consolidation_db_path()))
        briefing_memory_service.initialize_schema()
    briefing_interest_update_service = None
    if resolved_settings.memory_enabled or resolved_settings.interest_enabled:
        briefing_interest_update_service = InterestUpdateService(SqliteConnectionFactory(resolved_paths.memory_db_path()))
    briefing_tools = BriefingTools(
        BriefingService(
            calendar_service=_EmptyCalendarService(),
            task_service=_EmptyTaskService(),
            vector_store=_EmptyVectorStore(),
            briefing_narrator=AiBriefingNarrator(_AgentSummaryGeneratorPlaceholder()),
            feed_service=feed_service,
            feed_properties=FeedProperties(),
            interest_update_service=briefing_interest_update_service,
            reminder_service=reminder_service,
            memory_service=briefing_memory_service,
        )
    )
    url_fetch_tools = UrlContentFetchTools(UrlContentFetchService(UrlValidator()))
    web_search_properties = WebSearchProperties()
    web_search_service = WebSearchService(web_search_properties)
    web_search_orchestrator = WebSearchOrchestrator(
        web_search_service,
        WebPageFetcher(web_search_properties, WebPageExtractor()),
        WebSearchQueryPlanner(),
        WebSearchAggregator(),
    )
    web_search_tools = WebSearchTools(web_search_service)
    vector_store = SqliteVectorStore(SqliteConnectionFactory(resolved_paths.vector_store_db_path()))
    vector_service = VectorDocumentService(
        vector_store,
        OpenAiEmbeddingClient(resolved_settings),
        splitter=OverlappingTokenTextSplitter(500, 50),
    )
    vector_service.initialize_schema()
    vector_document_tools = VectorDocumentTools(vector_service)
    search_knowledge_tools = SearchKnowledgeTools(SearchKnowledgeService(vector_service, web_search_orchestrator))
    sound_notification_service = SoundNotificationService(
        SoundNotificationProperties(
            enabled=resolved_settings.sound_notification_enabled,
            command=resolved_settings.sound_notification_command,
            timeout_seconds=resolved_settings.sound_notification_timeout_seconds,
        )
    )
    sound_notification_tools = SoundNotificationTools(sound_notification_service)
    bluesky_post_tools = BlueskyPostTools(
        BlueskyPostService(
            BlueskyProperties(
                enabled=resolved_settings.bluesky_enabled,
                handle=resolved_settings.bluesky_handle,
                app_password=resolved_settings.bluesky_app_password,
                max_post_length=resolved_settings.bluesky_max_post_length,
            ),
            BlueskyApiClient(),
        )
    )
    system_prompt = system_prompt_loader()
    executor_kwargs_candidates = [
        {
            "memory_tools": memory_tools,
            "task_tools": task_tools,
            "google_calendar_tools": google_calendar_tools,
            "reminder_tools": reminder_tools,
            "feed_tools": feed_tools,
            "briefing_tools": briefing_tools,
            "url_fetch_tools": url_fetch_tools,
            "web_search_tools": web_search_tools,
            "vector_document_tools": vector_document_tools,
            "search_knowledge_tools": search_knowledge_tools,
            "sound_notification_tools": sound_notification_tools,
            "bluesky_post_tools": bluesky_post_tools,
        },
        {"memory_tools": memory_tools, "task_tools": task_tools},
        {"memory_tools": memory_tools},
        {"task_tools": task_tools},
        {"google_calendar_tools": google_calendar_tools},
        {"reminder_tools": reminder_tools},
        {"feed_tools": feed_tools},
        {"briefing_tools": briefing_tools},
        {"url_fetch_tools": url_fetch_tools},
        {"web_search_tools": web_search_tools},
        {"vector_document_tools": vector_document_tools},
        {"search_knowledge_tools": search_knowledge_tools},
        {"sound_notification_tools": sound_notification_tools},
        {"bluesky_post_tools": bluesky_post_tools},
        {},
    ]
    for executor_kwargs in executor_kwargs_candidates:
        try:
            executor = executor_factory(resolved_settings, system_prompt, **executor_kwargs)
            break
        except TypeError:
            continue
    else:
        executor = executor_factory(resolved_settings, system_prompt)
    return ReiAgent(
        executor=executor,
        max_messages=resolved_settings.chat_memory_max_messages,
        chat_history=chat_history,
        conversation_history_repository=repository,
    )


def create_command_registry(
    agent: ReiAgent,
    model_holder: ModelHolder,
    settings: Settings | None = None,
    paths: ReiPaths | None = None,
    task_service: object | None = None,
    google_calendar_service: object | None = None,
    briefing_service: object | None = None,
) -> CommandRegistry:
    registry = CommandRegistry()
    resolved_paths = paths or ReiPaths()
    models_service = None
    if settings is not None:
        models_service = OpenAiCompatibleModelsService(lambda: OpenAiModelsClient(settings))
    register_chat_commands(registry, agent, model_holder, models_service=models_service)
    register_config_commands(registry, ExternalConfigFileService(resolved_paths))
    register_task_commands(registry, task_service or TaskService())
    calendar_service = google_calendar_service
    if calendar_service is None and settings is not None:
        calendar_service = GoogleCalendarService(settings, _DisabledGoogleCalendarClient())
    if calendar_service is not None:
        register_schedule_commands(registry, calendar_service)
    reminder_service = ReminderService(SqliteConnectionFactory(resolved_paths.reminder_db_path()))
    reminder_service.initialize_schema()
    register_reminder_commands(registry, reminder_service)
    feed_service = FeedService(SqliteConnectionFactory(resolved_paths.feed_db_path()))
    feed_service.initialize_schema()
    feed_update_service = FeedUpdateService(feed_service, FeedFetcher(_fetch_feed_http_response))
    feed_summary_service = FeedSummaryService(
        feed_service,
        page_fetcher=DefaultFeedArticlePageFetcher(_DisabledWebPageFetcher()).fetch,
        summary_generator=_AgentSummaryGenerator(agent),
        feed_properties=FeedProperties(),
    )
    register_feed_commands(registry, feed_service, feed_update_service, feed_summary_service)
    vector_service = None
    if settings is not None:
        vector_store = SqliteVectorStore(SqliteConnectionFactory(resolved_paths.vector_store_db_path()))
        vector_service = VectorDocumentService(
            vector_store,
            OpenAiEmbeddingClient(settings),
            splitter=OverlappingTokenTextSplitter(500, 50),
        )
        vector_service.initialize_schema()
    briefing_memory_service = None
    if settings is not None and settings.memory_enabled:
        briefing_memory_service = MemoryService(SqliteConnectionFactory(resolved_paths.memory_consolidation_db_path()))
        briefing_memory_service.initialize_schema()
    interest_update_service = None
    interest_connection_factory = None
    if settings is not None:
        interest_connection_factory = SqliteConnectionFactory(resolved_paths.memory_db_path())
        interest_update_service = InterestUpdateService(interest_connection_factory)
    register_briefing_commands(
        registry,
        briefing_service
        or BriefingService(
            calendar_service=_briefing_calendar_service(calendar_service),
            task_service=_briefing_task_service(task_service),
            vector_store=VectorDocumentSimilarityAdapter(vector_service) if vector_service is not None else _EmptyVectorStore(),
            briefing_narrator=AiBriefingNarrator(_AgentSummaryGenerator(agent)),
            feed_service=feed_service,
            feed_properties=FeedProperties(),
            interest_update_service=interest_update_service,
            reminder_service=reminder_service,
            memory_service=briefing_memory_service,
        ),
    )
    web_search_properties = WebSearchProperties()
    web_search_service = WebSearchService(web_search_properties)
    web_search_orchestrator = WebSearchOrchestrator(
        web_search_service,
        WebPageFetcher(web_search_properties, WebPageExtractor()),
        WebSearchQueryPlanner(),
        WebSearchAggregator(),
    )
    register_search_commands(
        registry,
        SearchKnowledgeService(vector_service, web_search_orchestrator) if vector_service is not None else web_search_orchestrator,
    )
    if vector_service is not None:
        register_embed_commands(registry, vector_service)
    if settings is not None and vector_service is not None and interest_update_service is not None:
        conversation_repository = ConversationHistoryRepository(interest_connection_factory)
        if settings.chat_memory_initialize_schema == "always":
            conversation_repository.initialize_schema()
        interest_properties = _interest_properties_from_settings(settings)
        register_interest_commands(
            registry,
            interest_update_service,
            InterestDiscoveryJob(
                ConversationInterestService(
                    ConversationHistoryService(conversation_repository),
                    LlmInterestTopicExtractor(_AgentChatModel(agent)),
                    interest_properties,
                ),
                SearchKnowledgeService(vector_service, web_search_orchestrator),
                interest_update_service,
                interest_properties,
            ),
        )
    if settings is not None:
        bluesky_connection_factory = SqliteConnectionFactory(resolved_paths.bluesky_db_path())
        bluesky_conversation_repository = BlueskyReplyConversationRepository(bluesky_connection_factory)
        bluesky_conversation_repository.initialize_schema()
        bluesky_post_service = BlueskyPostService(
            BlueskyProperties(
                enabled=settings.bluesky_enabled,
                handle=settings.bluesky_handle,
                app_password=settings.bluesky_app_password,
                max_post_length=settings.bluesky_max_post_length,
            ),
            BlueskyApiClient(),
            conversation_repository=bluesky_conversation_repository,
        )
        register_bsky_commands(registry, bluesky_post_service, bluesky_conversation_repository)
    if settings is not None and settings.memory_enabled:
        memory_service = briefing_memory_service or MemoryService(SqliteConnectionFactory(resolved_paths.memory_consolidation_db_path()))
        memory_service.initialize_schema()
        conversation_repository = ConversationHistoryRepository(SqliteConnectionFactory(resolved_paths.memory_db_path()))
        if settings.chat_memory_initialize_schema == "always":
            conversation_repository.initialize_schema()
        memory_consolidator = MemoryConsolidatorService(
            llm_client=getattr(agent, "chat", lambda prompt: ""),
            conversation_history_repository=conversation_repository,
        )
        register_memory_commands(
            registry,
            memory_service,
            memory_exporter=MemoryExporter(memory_service),
            memory_consolidator=memory_consolidator,
            sensitive_info_detector=SensitiveInfoDetector(),
            conflict_resolver=MemoryConflictResolver(),
        )
    return registry


class _DisabledGoogleCalendarClient:
    def authorize(self, force_reauthorize=True):
        raise RuntimeError("Google Calendar client is not configured")

    def refresh_token(self):
        raise RuntimeError("Google Calendar client is not configured")

    def list_events(self, calendar_id, start, end):
        raise RuntimeError("Google Calendar client is not configured")

    def create_event(self, calendar_id, summary, start, end, location, description):
        raise RuntimeError("Google Calendar client is not configured")


class _DisabledWebPageFetcher:
    def fetch(self, result):
        raise RuntimeError("web page fetcher is not configured")


class _EmptyCalendarService:
    def list_events_for_date(self, target_date):
        return []


class _EmptyTaskService:
    def list_open(self):
        return []


class _EmptyVectorStore:
    def similarity_search(self, query, top_k=3):
        return []


def _briefing_calendar_service(calendar_service):
    if calendar_service is not None and hasattr(calendar_service, "list_events_for_date"):
        return calendar_service
    return _EmptyCalendarService()


def _briefing_task_service(task_service):
    if task_service is not None and hasattr(task_service, "list_open"):
        return task_service
    return _EmptyTaskService()


class _AgentSummaryGenerator:
    def __init__(self, agent: ReiAgent):
        self.agent = agent

    def generate(self, prompt: str) -> str:
        return self.agent.chat(prompt)


class _AgentChatModel:
    def __init__(self, agent: ReiAgent):
        self.agent = agent

    def invoke(self, prompt: str) -> str:
        return self.agent.chat(prompt)


class _AgentSummaryGeneratorPlaceholder:
    def generate(self, prompt: str) -> str:
        return prompt


def _interest_properties_from_settings(settings: Settings) -> InterestProperties:
    return InterestProperties(
        enabled=settings.interest_enabled,
        lookback_days=settings.interest_lookback_days,
        message_limit=settings.interest_message_limit,
        min_score=settings.interest_min_score,
        max_topics=settings.interest_max_topics,
        recent_hours=settings.interest_recent_hours,
        vector_top_k=settings.interest_vector_top_k,
        web_top_k=settings.interest_web_top_k,
        topic_update_interval_hours=settings.interest_topic_update_interval_hours,
        past_query_lookback_days=settings.interest_past_query_lookback_days,
    )


def _fetch_feed_http_response(url: str) -> FeedHttpResponse:
    request = urllib.request.Request(url, headers={"User-Agent": "rei/0.1"})
    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            body = response.read().decode(response.headers.get_content_charset() or "utf-8", errors="replace")
            return FeedHttpResponse(response.status, body)
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        return FeedHttpResponse(error.code, body)


def main(
    argv: Sequence[str] | None = None,
    *,
    agent_factory: Callable[[], ReiAgent] = create_agent,
    shell_factory: type[Shell] = Shell,
    model_name: str | None = None,
    stdout: TextIO = sys.stdout,
    stderr: TextIO = sys.stderr,
) -> int:
    parser = _ArgumentParser(prog="rei", stderr=stderr)
    parser.add_argument("prompt", nargs="*", help="メッセージ")

    try:
        args = parser.parse_args(list(argv) if argv is not None else None)
    except SystemExit as error:
        return int(error.code)

    try:
        agent = agent_factory()
    except Exception as error:
        print(f"[error] {error}", file=stderr)
        return 1
    if not args.prompt:
        settings = Settings.from_env()
        paths = ReiPaths()
        model_holder = ModelHolder(settings.chat_model)
        memory_consolidator = None
        if settings.memory_enabled:
            conversation_repository = ConversationHistoryRepository(SqliteConnectionFactory(paths.memory_db_path()))
            if settings.chat_memory_initialize_schema == "always":
                conversation_repository.initialize_schema()
            memory_consolidator = MemoryConsolidatorService(
                llm_client=getattr(agent, "chat", lambda prompt: ""),
                conversation_history_repository=conversation_repository,
            )
        sound_notification_service = SoundNotificationService(
            SoundNotificationProperties(
                enabled=settings.sound_notification_enabled,
                command=settings.sound_notification_command,
                timeout_seconds=settings.sound_notification_timeout_seconds,
            )
        )
        shell = shell_factory(
            agent=agent,
            model_name=model_name or model_holder.get,
            command_registry=create_command_registry(agent, model_holder, settings=settings, paths=paths),
            memory_consolidator=memory_consolidator,
            completion_notifier=sound_notification_service.notify,
            chat_response_narrator=ChatResponseNarrator(sound_notification_service),
        )
        return shell.run(stdout=stdout, stderr=stderr)

    try:
        print(agent.chat(" ".join(args.prompt)), file=stdout)
    except Exception as error:
        print(f"[error] {error}", file=stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
