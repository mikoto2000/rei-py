from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from rei.core_tools import CoreTools
from rei.settings import Settings


_TOOL_SPECS = [
    ("executeExternalProgram", "外部プログラムを実行します。", "execute_external_program"),
    ("rollDice", "x 面サイコロをひとつ振る", "roll_dice"),
    ("today", "今日の日付を yyyy-MM-dd 形式で取得します", "today"),
    ("now", "現在時刻を ISO-8601 形式で取得します", "now"),
    ("findFile", "ファイルを検索します（.gitignore を尊重）", "find_file"),
    ("listFile", "ファイル一覧を取得します（.gitignore を尊重）", "list_file"),
    ("grep", "指定したディレクトリ配下のテキストを正規表現検索します", "grep"),
    ("readTextFile", "テキストファイルをすべて読み込む。", "read_text_file"),
    ("writeTextFile", "テキストファイルに書き込みます。", "write_text_file"),
    ("deleteFile", "ファイルを削除します。", "delete_file"),
    ("copyFile", "ファイルをコピーします。", "copy_file"),
    ("moveFile", "ファイルを移動します。", "move_file"),
]


def build_langchain_tools(
    core_tools: CoreTools | None = None,
    structured_tool_cls: Any | None = None,
) -> list[Any]:
    tools = core_tools or CoreTools()
    structured_tool = structured_tool_cls or _import_structured_tool()
    return [
        structured_tool.from_function(
            func=getattr(tools, method_name),
            name=name,
            description=description,
        )
        for name, description, method_name in _TOOL_SPECS
    ]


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
    tools = build_langchain_tools(core_tools, structured_tool_cls=structured_tool_cls)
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
        chunks: list[str] = []
        for chunk in self.executor.stream(
            {
                "input": message,
                "chat_history": list(self.chat_history),
            }
        ):
            text = self._chunk_text(chunk)
            if not text:
                continue
            chunks.append(text)
            yield text
        self._append_chat_history(message, "".join(chunks))

    def _append_chat_history(self, message: str, output: str) -> None:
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
