from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from rei.core_tools import CoreTools
from rei.settings import Settings


_TOOL_SPECS = [
    ("executeExternalProgram", "外部プログラムを実行します。", "execute_external_program"),
    ("rollDice", "x 面サイコロをひとつ振る", "roll_dice"),
    ("today", "今日の日付を yyyy-MM-dd 形式で取得します", "today"),
    ("now", "現在時刻を ISO-8601 形式で取得します", "now"),
    ("findFile", "ファイルを検索します（.gitignore を尊重）", "find_file_tool"),
    ("listFile", "ファイル一覧を取得します（.gitignore を尊重）", "list_file_tool"),
    ("grep", "指定したディレクトリ配下のテキストを正規表現検索します", "grep_tool"),
    ("readTextFile", "テキストファイルをすべて読み込む。", "read_text_file_tool"),
    ("readPdfFile", "PDF ファイルから本文テキストを抽出して読み込む。", "read_pdf_file_tool"),
    ("writeTextFile", "テキストファイルに書き込みます。", "write_text_file_tool"),
    ("readBinaryFile", "バイナリファイルをすべて読み込む。", "read_binary_file_tool"),
    ("writeBinaryFile", "バイナリファイルに書き込みます。", "write_binary_file_tool"),
    ("deleteFile", "ファイルを削除します。", "delete_file"),
    ("copyFile", "ファイルをコピーします。", "copy_file_tool"),
    ("moveFile", "ファイルを移動します。", "move_file_tool"),
]

_MEMORY_TOOL_SPECS = [
    ("memoryList", "保存済みのアクティブな記憶を一覧します。", "memory_list"),
    ("memorySearch", "保存済みの記憶を検索します。", "memory_search"),
    ("memorySave", "重要な情報を記憶として保存します。", "memory_save"),
    ("memoryForget", "指定した記憶を削除済みにします。", "memory_forget"),
]

_TASK_TOOL_SPECS = [
    ("taskList", "未完了タスクを一覧します", "task_list"),
    ("taskCreate", "タスクを作成します。dueDate は yyyy-MM-dd 形式です。", "task_create"),
    ("taskUpdate", "タスクを更新します。title, dueDate, priority, tags のうち必要な項目だけ指定できます。dueDate は yyyy-MM-dd 形式です。", "task_update"),
    ("taskComplete", "タスクを完了にします", "task_complete"),
    ("taskUpdateDeadline", "タスクの期限を更新します。dueDate は yyyy-MM-dd 形式です。null または空文字で期限をクリアします。", "task_update_deadline"),
    ("taskDelete", "タスクを削除します", "task_delete"),
]

_GOOGLE_CALENDAR_TOOL_SPECS = [
    ("googleCalendarListEvents", "Google Calendar の予定を指定期間で一覧します。日時は ISO-8601 形式で指定します。", "google_calendar_list_events"),
    ("googleCalendarListEventsForDate", "Google Calendar の予定を指定日で一覧します。日付は yyyy-MM-dd 形式で指定します。", "google_calendar_list_events_for_date"),
    ("googleCalendarCreateEvent", "Google Calendar に予定を作成します。日時は ISO-8601 形式で指定します。", "google_calendar_create_event"),
]

_REMINDER_TOOL_SPECS = [
    ("reminderCreate", "リマインドを作成します。remindAt を指定するか、targetAt と minutesBefore を組み合わせて指定してください。日時は ISO-8601 形式です。", "reminder_create"),
    ("reminderList", "未通知のリマインドを一覧します", "reminder_list"),
]

_FEED_TOOL_SPECS = [
    ("feedList", "登録済み RSS/Atom フィード一覧を返します。", "feed_list"),
    ("feedAdd", "RSS/Atom フィードを登録します。", "feed_add"),
    ("feedDelete", "登録済み RSS/Atom フィードを削除します。", "feed_delete"),
    ("feedUpdate", "RSS/Atom フィードを更新します。id が null の場合は全件更新します。", "feed_update"),
    ("feedSummarizeBriefing", "昨日 00:00 から現在までの新着記事をまとめて要約します。", "feed_summarize_briefing"),
    ("feedSummarizeItem", "指定した記事 ID の見出し情報だけを使って要約します。", "feed_summarize_item"),
]

_BRIEFING_TOOL_SPECS = [
    ("dailyBriefing", "今日の日次ブリーフィングを返します。予定、未完了タスク、リマインダー、関連文書、注意点、次アクションをまとめて確認できます。", "daily_briefing"),
]

_URL_FETCH_TOOL_SPECS = [
    ("fetchUrlContent", "指定した URL の内容を読み込みます。http/https のみ対応します。", "fetch_url_content"),
]

_WEB_SEARCH_TOOL_SPECS = [
    ("webSearch", "Web 検索を実行します。query と任意の limit を指定できます。", "web_search"),
]

_VECTOR_DOCUMENT_TOOL_SPECS = [
    ("vectorDocumentAdd", "ファイル群をベクトルストアに追加または再登録します。引数はファイルパスの一覧です。", "vector_document_add"),
    ("vectorDocumentSearch", "ベクトルストアに登録済みの文書を類似検索します。query は必須です。topK, threshold, source は必要な場合だけ指定できます。", "vector_document_search"),
    ("vectorDocumentList", "ベクトルストアに登録済みの文書一覧を返します。", "vector_document_list"),
    ("vectorDocumentDeleteByDocId", "docId を指定してベクトルストアから文書を削除します。削除できた場合は true を返します。", "vector_document_delete_by_doc_id"),
    ("vectorDocumentDeleteBySource", "source に一致する文書群をベクトルストアから削除します。返り値は削除した文書数です。", "vector_document_delete_by_source"),
]

_SEARCH_KNOWLEDGE_TOOL_SPECS = [
    ("searchKnowledge", "必要なときだけ Web 検索とベクトル検索をまとめて実行します。最新情報、出典確認、ローカル文書確認が必要な場合に使います。", "search_knowledge"),
]

_SOUND_NOTIFICATION_TOOL_SPECS = [
    ("soundNotify", "音声通知を実行します。ユーザーへの重要なお知らせ・リマインダー・アラートを音声で伝えたいときに使用します。", "sound_notify"),
]

_BLUESKY_POST_TOOL_SPECS = [
    ("blueskyPost", "Bluesky にメッセージを投稿する。成功した場合は投稿 URL を返します。", "bluesky_post"),
]


@dataclass(frozen=True)
class ChatStreamEvent:
    kind: str
    text: str


def build_langchain_tools(
    core_tools: CoreTools | None = None,
    memory_tools: Any | None = None,
    task_tools: Any | None = None,
    google_calendar_tools: Any | None = None,
    reminder_tools: Any | None = None,
    feed_tools: Any | None = None,
    briefing_tools: Any | None = None,
    url_fetch_tools: Any | None = None,
    web_search_tools: Any | None = None,
    vector_document_tools: Any | None = None,
    search_knowledge_tools: Any | None = None,
    sound_notification_tools: Any | None = None,
    bluesky_post_tools: Any | None = None,
    mcp_tools: list[Any] | None = None,
    structured_tool_cls: Any | None = None,
) -> list[Any]:
    tools = core_tools or CoreTools()
    structured_tool = structured_tool_cls or _import_structured_tool()
    specs = [(tools, _TOOL_SPECS)]
    if memory_tools is not None:
        specs.append((memory_tools, _MEMORY_TOOL_SPECS))
    if task_tools is not None:
        specs.append((task_tools, _TASK_TOOL_SPECS))
    if google_calendar_tools is not None:
        specs.append((google_calendar_tools, _GOOGLE_CALENDAR_TOOL_SPECS))
    if reminder_tools is not None:
        specs.append((reminder_tools, _REMINDER_TOOL_SPECS))
    if feed_tools is not None:
        specs.append((feed_tools, _FEED_TOOL_SPECS))
    if briefing_tools is not None:
        specs.append((briefing_tools, _BRIEFING_TOOL_SPECS))
    if url_fetch_tools is not None:
        specs.append((url_fetch_tools, _URL_FETCH_TOOL_SPECS))
    if web_search_tools is not None:
        specs.append((web_search_tools, _WEB_SEARCH_TOOL_SPECS))
    if vector_document_tools is not None:
        specs.append((vector_document_tools, _VECTOR_DOCUMENT_TOOL_SPECS))
    if search_knowledge_tools is not None:
        specs.append((search_knowledge_tools, _SEARCH_KNOWLEDGE_TOOL_SPECS))
    if sound_notification_tools is not None:
        specs.append((sound_notification_tools, _SOUND_NOTIFICATION_TOOL_SPECS))
    if bluesky_post_tools is not None:
        specs.append((bluesky_post_tools, _BLUESKY_POST_TOOL_SPECS))
    built_tools = [
        structured_tool.from_function(
            func=getattr(tool_source, method_name),
            name=name,
            description=description,
        )
        for tool_source, tool_specs in specs
        for name, description, method_name in tool_specs
    ]
    return [*built_tools, *(mcp_tools or [])]


def build_agent_executor(
    settings: Settings,
    system_prompt: str,
    *,
    core_tools: CoreTools | None = None,
    chat_model_factory: Any | None = None,
    prompt_cls: Any | None = None,
    messages_placeholder_cls: Any | None = None,
    agent_factory: Any | None = None,
    executor_cls: Any | None = None,
    structured_tool_cls: Any | None = None,
    memory_tools: Any | None = None,
    task_tools: Any | None = None,
    google_calendar_tools: Any | None = None,
    reminder_tools: Any | None = None,
    feed_tools: Any | None = None,
    briefing_tools: Any | None = None,
    url_fetch_tools: Any | None = None,
    web_search_tools: Any | None = None,
    vector_document_tools: Any | None = None,
    search_knowledge_tools: Any | None = None,
    sound_notification_tools: Any | None = None,
    bluesky_post_tools: Any | None = None,
    mcp_tools: list[Any] | None = None,
) -> Any:
    chat_model_factory = chat_model_factory or _import_chat_openai()
    prompt_cls = prompt_cls or _import_chat_prompt_template()
    messages_placeholder_cls = messages_placeholder_cls or _import_messages_placeholder()
    agent_factory = agent_factory or _import_create_tool_calling_agent()
    executor_cls = executor_cls or _import_agent_executor()

    llm = chat_model_factory(
        base_url=settings.openai_base_url,
        api_key=settings.openai_api_key,
        model=settings.chat_model,
        temperature=settings.temperature,
        streaming=True,
    )
    tools = build_langchain_tools(
        core_tools,
        memory_tools=memory_tools,
        task_tools=task_tools,
        google_calendar_tools=google_calendar_tools,
        reminder_tools=reminder_tools,
        feed_tools=feed_tools,
        briefing_tools=briefing_tools,
        url_fetch_tools=url_fetch_tools,
        web_search_tools=web_search_tools,
        vector_document_tools=vector_document_tools,
        search_knowledge_tools=search_knowledge_tools,
        sound_notification_tools=sound_notification_tools,
        bluesky_post_tools=bluesky_post_tools,
        mcp_tools=mcp_tools,
        structured_tool_cls=structured_tool_cls,
    )
    prompt = prompt_cls.from_messages(
        [
            ("system", system_prompt),
            messages_placeholder_cls("chat_history", optional=True),
            ("human", "{input}"),
            messages_placeholder_cls("agent_scratchpad"),
        ]
    )
    agent = agent_factory(llm, tools, prompt)
    return executor_cls(agent=agent, tools=tools, verbose=False)


@dataclass
class ReiAgent:
    executor: Any
    max_messages: int
    chat_history: list[dict[str, str]] = field(default_factory=list)
    conversation_id: str = "default"
    conversation_history_repository: Any | None = None
    timestamp_ms_factory: Callable[[], int] = lambda: int(time.time() * 1000)

    def chat(self, message: str) -> str:
        response = self.executor.invoke(
            {
                "input": message,
                "chat_history": list(self.chat_history),
            }
        )
        output = response["output"] if isinstance(response, dict) else str(response)
        self._append_chat_history(message, output)
        return output

    def stream_chat(self, message: str):
        for event in self.stream_chat_events(message):
            if event.kind == "answer":
                yield event.text

    def stream_chat_events(self, message: str):
        answer_chunks: list[str] = []
        previous_thinking = ""
        for chunk in self.executor.stream(
            {
                "input": message,
                "chat_history": list(self.chat_history),
            }
        ):
            thinking = self._chunk_thinking(chunk)
            if thinking:
                delta = self._thinking_delta(thinking, previous_thinking)
                previous_thinking = thinking
                if delta:
                    yield ChatStreamEvent("thinking", delta)
            text = self._chunk_text(chunk)
            if not text:
                continue
            answer_chunks.append(text)
            yield ChatStreamEvent("answer", text)
        self._append_chat_history(message, "".join(answer_chunks))

    def _append_chat_history(self, message: str, output: str) -> None:
        if self.conversation_history_repository is not None:
            self.conversation_history_repository.append_user_message(
                self.conversation_id,
                message,
                timestamp_ms=self.timestamp_ms_factory(),
            )
            self.conversation_history_repository.append_assistant_message(
                self.conversation_id,
                output,
                timestamp_ms=self.timestamp_ms_factory(),
            )
        self.chat_history.extend(
            [
                {"role": "human", "content": message},
                {"role": "ai", "content": output},
            ]
        )
        self.chat_history = self.chat_history[-self.max_messages :]

    def _chunk_text(self, chunk: Any) -> str:
        if isinstance(chunk, str):
            return chunk
        if isinstance(chunk, dict):
            value = chunk.get("output")
            return "" if value is None else str(value)
        return str(chunk)

    def _chunk_thinking(self, chunk: Any) -> str:
        if not isinstance(chunk, dict):
            return ""
        return self._thinking_value(chunk)

    def _thinking_value(self, value: Any) -> str:
        if not isinstance(value, dict):
            return ""
        for key, item in value.items():
            normalized = key.lower().replace("-", "_")
            if normalized in ("thinking", "reasoning", "reasoning_content", "reasoningcontent"):
                return "" if item is None else str(item)
        for item in value.values():
            nested = self._thinking_value(item)
            if nested:
                return nested
        return ""

    def _thinking_delta(self, current: str, previous: str) -> str:
        if current.startswith(previous):
            return current[len(previous) :]
        return current


def _import_structured_tool() -> Any:
    try:
        from langchain_core.tools import StructuredTool
    except ModuleNotFoundError as error:
        raise RuntimeError("LangChain is not installed. Install rei dependencies first.") from error
    return StructuredTool


def _import_chat_openai() -> Any:
    try:
        from langchain_openai import ChatOpenAI
    except ModuleNotFoundError as error:
        raise RuntimeError("langchain-openai is not installed. Install rei dependencies first.") from error
    return ChatOpenAI


def _import_chat_prompt_template() -> Any:
    try:
        from langchain_core.prompts import ChatPromptTemplate
    except ModuleNotFoundError as error:
        raise RuntimeError("LangChain is not installed. Install rei dependencies first.") from error
    return ChatPromptTemplate


def _import_messages_placeholder() -> Any:
    try:
        from langchain_core.prompts import MessagesPlaceholder
    except ModuleNotFoundError as error:
        raise RuntimeError("LangChain is not installed. Install rei dependencies first.") from error
    return MessagesPlaceholder


def _import_create_tool_calling_agent() -> Any:
    try:
        from langchain.agents import create_tool_calling_agent
    except ModuleNotFoundError as error:
        raise RuntimeError("LangChain is not installed. Install rei dependencies first.") from error
    return create_tool_calling_agent


def _import_agent_executor() -> Any:
    try:
        from langchain.agents import AgentExecutor
    except ModuleNotFoundError as error:
        raise RuntimeError("LangChain is not installed. Install rei dependencies first.") from error
    return AgentExecutor
