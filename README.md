# rei

`rei` is a LangChain port of the core Rei AI assistant shell.

The current port covers the Spring AI agent core:

- OpenAI-compatible chat model settings from `REI_OPENAI_*`
- Rei `application.yaml` loading with `.rei/application.yaml` overrides
- Rei system prompt loading from `REI_AI_SYSTEM_PROMPT`, `application.yaml`, or the packaged default
- LangChain tool-calling agent construction
- In-process chat history with a `REI_CHAT_MEMORY_MAX_MESSAGES` limit
- Core tools ported from `dev.mikoto2000.rei.core.Tools`
- A minimal `rei` CLI entry point

## Setup

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

## Configuration

Built-in defaults are provided by `rei/application.yaml`.

You can override them from the current working directory with `.rei/application.yaml`:

```yaml
spring:
  ai:
    openai:
      base-url: http://127.0.0.1:11434
      api-key: dummy-key
      chat:
        options:
          model: qwen3.5:122b
          temperature: 0.3
rei:
  core:
    system-prompt: classpath:/system_prompt.md
    chat-memory-max-messages: 100
```

Environment variables have the highest priority:

```bash
export REI_OPENAI_BASE_URL=http://localhost:11434
export REI_OPENAI_API_KEY=dummy-key
export REI_OPENAI_CHAT_MODEL=qwen3.5:122b
```

`REI_OPENAI_BASE_URL` and `spring.ai.openai.base-url` may be written like the Java version, for example `http://localhost:11434`.
When the URL has no path, `rei` passes `http://localhost:11434/v1` to the OpenAI Python SDK.

Optional:

```bash
export REI_AI_SYSTEM_PROMPT=/path/to/system-prompt.md
export REI_CHAT_TEMPERATURE=0.3
export REI_CHAT_MEMORY_MAX_MESSAGES=100
```

## Usage

Start the interactive AI shell:

```bash
rei
```

Inside the shell, normal input is sent to chat. Slash commands include:

```text
/help
/version
/paste
/exit
/quit
```

Run a one-shot chat prompt:

```bash
rei "今日の作業を整理して"
```

## Tests

The unit tests avoid network calls and do not require LangChain to be installed.

```bash
python3 -m unittest discover -s tests
```
