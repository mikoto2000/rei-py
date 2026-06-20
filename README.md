# rei

`rei` は、Java/Spring AI 版 Rei を Python/LangChain へ移植したローカル AI 秘書シェルです。OpenAI 互換 API を使った対話を中心に、予定、タスク、メモリ、RSS、リマインド、Web 検索、RAG、Bluesky、MCP 連携を 1 つの CLI から扱います。

## 主な機能

- OpenAI 互換 chat / embedding API
- Java 版互換の `application.yaml` と `.rei/application.yaml` 上書き
- 対話履歴の `.rei/memory.db` 永続化
- `/model` `/models` `/chat` などの chat 操作
- memory の保存、検索、整理、エクスポート
- Google Calendar / Task 向けコマンドと agent tools
- RSS/Atom feed 登録、更新、要約
- 日次ブリーフィング
- リマインダー
- URL fetch、Web search、vector document RAG、search knowledge
- sound notification
- Bluesky 投稿、返信、履歴
- Interest discovery
- MCP stdio server 設定読み込みと tool 登録口
- background job 登録用 scheduler abstraction

## セットアップ

```bash
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -e .
```

任意機能:

```bash
python -m pip install -e '.[mcp]'
```

## 外部設定ファイル

組み込み既定値は `rei/application.yaml` にあります。起動ディレクトリ配下の `.rei/application.yaml` が存在する場合は自動で読み込みます。

設定の優先順位:

1. 環境変数
2. `.rei/application.yaml`
3. 組み込み `application.yaml`

テンプレート作成:

```text
/config init
/config init --force
```

例:

```yaml
spring:
  ai:
    openai:
      base-url: http://127.0.0.1:11434
      api-key: dummy-key
      chat:
        options:
          model: qwen3.5:9b
          temperature: 0.3
      embedding:
        options:
          model: qwen3-embedding:8b
rei:
  memory:
    enabled: true
  web-search:
    enabled: true
  interest:
    enabled: true
    cron: "0 0 7 * * *"
  feed:
    cron: "0 0 4 * * *"
```

主な環境変数:

| 変数 | デフォルト | 説明 |
| --- | --- | --- |
| `REI_OPENAI_BASE_URL` | `http://localhost:11434` | OpenAI 互換 API の base URL。path がない場合は Python SDK へ `/v1` を付けて渡します |
| `REI_OPENAI_API_KEY` | `dummy-key` | API key |
| `REI_OPENAI_CHAT_MODEL` | packaged default | chat model |
| `REI_OPENAI_EMBEDDING_MODEL` | `qwen3-embedding:8b` | embedding model |
| `REI_CHAT_MEMORY_MAX_MESSAGES` | `100` | chat history 注入件数 |
| `REI_MEMORY_ENABLED` | `true` | memory / chat history 永続化 |
| `REI_WEB_SEARCH_ENABLED` | `false` | Web search |
| `REI_FEED_CRON` | `0 0 4 * * *` | feed update job |
| `REI_INTEREST_ENABLED` | `false` | interest discovery job |
| `REI_INTEREST_CRON` | `0 0 7 * * *` | interest discovery cron |
| `REI_BLUESKY_ENABLED` | `false` | Bluesky 投稿 |
| `REI_BLUESKY_REPLY_ENABLED` | `false` | Bluesky 自動返信 |
| `REI_MCP_ENABLED` | `false` | MCP client |

## 使い方

対話シェル:

```bash
rei
```

ワンショット:

```bash
rei "今日の作業を整理して"
```

主な slash command:

```text
/help
/model
/models
/memory list
/task list
/reminder list
/feed list
/briefing today
/search QUERY
/embed list
/interest list
/interest discover
/bsky history-users
/exit
```

## MCP

Java 版と同じく、`.rei/mcp-servers.json` は Claude Desktop 互換形式です。

```bash
export REI_MCP_ENABLED=true
export REI_MCP_STDIO_SERVERS_CONFIG=file:$PWD/.rei/mcp-servers.json
```

```json
{
  "mcpServers": {
    "filesystem": {
      "command": "npx",
      "args": ["-y", "@modelcontextprotocol/server-filesystem", "/workspaces/rei"]
    }
  }
}
```

Python 版では MCP stdio server の設定読み込み、起動/終了管理、tool 登録口、tool エラー整形までを実装しています。実 MCP protocol の詳細連携は optional dependency `mcp` 側へ分離しています。

## Java 版からの移行

Python 版は起動ディレクトリ配下の `.rei` を Java 版と同じ配置で使います。

- `.rei/application.yaml`: そのまま利用できます。未対応キーは無視されます。
- `.rei/memory.db`: `SPRING_AI_CHAT_MEMORY` を Python 版も読み書きします。
- `.rei/vectorstore.db`: Python 版の vector document 機能が使用します。
- `.rei/feed.db`: feed 登録と取得済み item を保存します。
- `.rei/reminder.db`: reminder を保存します。
- `.rei/bluesky.db`: Bluesky reply state / conversation を保存します。
- `.rei/mcp-servers.json`: Claude Desktop 互換形式を読み込みます。

Java 版と Python 版を同じ `.rei` で併用する場合は、同時起動による SQLite 書き込み競合を避けてください。

## ローカル DB schema

移行時に意識する主な schema:

| DB | 主なテーブル | 用途 |
| --- | --- | --- |
| `.rei/memory.db` | `SPRING_AI_CHAT_MEMORY` | chat history |
| `.rei/memory.db` | `interest_updates` | interest discovery の検索結果 |
| `.rei/memory-consolidation.db` | `memories` | 長期 memory |
| `.rei/vectorstore.db` | `vector_documents`, `vector_document_chunks` | RAG |
| `.rei/feed.db` | `feeds`, `feed_items` | RSS/Atom |
| `.rei/reminder.db` | `reminders` | reminders |
| `.rei/bluesky.db` | `bluesky_reply_user_state`, `bluesky_reply_daily_count`, `bluesky_reply_conversations` | Bluesky reply |

## テスト

```bash
python -m unittest
```

テストは外部 API へ接続しない fake 中心です。
