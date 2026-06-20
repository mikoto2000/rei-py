# Rei Python Full Port Plan

## 方針

- t_wada の TDD に従い、各機能は失敗するテストを先に追加してから実装する。
- 1 コミットは 1 つの意味のあるスライスに限定する。
- Java 版 `rei` のユーザー向け挙動を優先し、内部設計は Python / LangChain に自然な形へ寄せる。
- 外部 API を呼ぶ機能は、HTTP クライアントや LLM を差し替え可能にしてユニットテストではネットワークを使わない。
- 永続化は原則 `.rei/` 配下に置き、Java 版と同じファイル名を優先する。
- 既存の `rei/application.yaml` と `.rei/application.yaml` の優先順位を維持する。

## 完了済み

- [x] Python パッケージ名と CLI 名を `rei` に統一する。
- [x] `application.yaml` / `.rei/application.yaml` / 環境変数の設定読み込みを実装する。
- [x] LangChain tool-calling agent の基本構成を実装する。
- [x] Java 版 `Tools` の基本ツールを一部移植する。
- [x] `rei` 引数なし起動時の対話ループを追加する。
- [x] 通常入力を chat として扱う。
- [x] `/help` `/version` `/paste` `/exit` `/quit` を実装する。

## Phase 1: CLI 基盤とアプリケーション骨格

- [x] `/` コマンドのディスパッチャを実装する。
- [x] サブコマンドを登録できる `CommandRegistry` を追加する。
- [x] 未知コマンドのエラーメッセージを Java 版に寄せる。
- [x] `\` 行末継続による複数行入力を実装する。
- [x] `Ctrl+C` 相当の行キャンセルと `EOF` 終了のテストを追加する。
- [x] 入力履歴ファイル `.rei/history` を実装する。
- [x] Java 版 `formatUserInput` 相当の入力表示を実装する。
- [x] `/help` で登録済みコマンド一覧を表示する。
- [x] `/version` のバージョン取得元を package metadata にする。

## Phase 2: 設定とパス管理

- [x] Java 版 `ReiPaths` 相当を Python に移植する。
- [x] `.rei/` ディレクトリ作成処理を共通化する。
- [x] `/config path` を実装する。
- [x] `/config init` を実装する。
- [x] `/config init --force` を実装する。
- [x] 組み込み `application.yaml` から外部設定テンプレートを生成する。
- [x] 設定値の型変換とバリデーションを追加する。
- [x] 設定読み込み失敗時のユーザー向けエラーを追加する。

## Phase 3: Chat とモデル管理

- [x] `/chat` コマンドを明示的に実装する。
- [x] `/model` で現在の chat model を表示する。
- [x] `/model MODEL` で chat model を切り替える。
- [x] `/models` で OpenAI 互換 API の model list を表示する。
- [x] chat response の streaming 表示を実装する。
- [x] reasoning / thinking metadata の差分表示を実装する。
- [x] inline file attachment 相当を設計して実装する。
- [x] chat timeout とキャンセル処理を追加する。
- [x] chat エラー時の root cause 整形を Java 版に寄せる。
- [x] chat 完了時の通知フックを追加する。

## Phase 4: SQLite 永続化基盤

- [x] `.rei/memory.db` を作成する。
- [x] DB schema migration の仕組みを追加する。
- [x] repository 層のテスト用 temporary DB fixture を追加する。
- [x] SQLite connection / transaction helper を追加する。
- [x] DB ロック、破損、schema 不一致時のエラー方針を決める。
- [x] Java 版の datasource 設定に対応する Python 設定を追加する。

## Phase 5: 会話履歴と Memory

- [x] 会話履歴を `.rei/memory.db` に保存する。
- [x] LangChain agent へ永続化済み会話履歴を注入する。
- [x] `rei.memory.enabled` を実装する。
- [x] Memory model: `Memory`, `MemoryScope`, `MemoryStatus`, `MemoryType` を移植する。
- [x] `MemoryService` を移植する。
- [x] `SensitiveInfoDetector` を移植する。
- [x] `MemoryConflictResolver` を移植する。
- [x] `MemoryConsolidatorService` を移植する。
- [x] `MemoryExporter` を移植する。
- [x] `/memory list` を実装する。
- [x] `/memory search` を実装する。
- [x] `/memory forget` を実装する。
- [x] `/memory export` を実装する。
- [x] `/memory summarize` を実装する。
- [x] `/memory consolidate` を実装する。
- [x] auto-trigger 条件を実装する。
- [x] consolidation suggestion を chat 後に表示する。
- [x] memory 関連 AI ツールを LangChain tool として登録する。

## Phase 6: Core Tools の完全移植

- [x] `readPdfFile` を実装する。
- [x] `readBinaryFile` を実装する。
- [x] `writeBinaryFile` を実装する。
- [x] `copyFile` / `moveFile` の overwrite semantics を Java 版に完全一致させる。
- [x] `executeExternalProgram` の stdout / stderr / exit code 表示を Java 版に寄せる。
- [x] `git ls-files` fallback の仕様を明文化してテストを追加する。
- [x] LangChain tool schema の引数名を Java 版 `@Tool` と揃える。

## Phase 7: タスク管理

- [x] Java 版 `Task` / `TaskStatus` / `TaskQuery` を移植する。
- [x] タスク永続化先を決める。Google Tasks とローカル DB の責務を分ける。
- [x] `TaskService` を移植する。
- [x] `/task auth` を実装する。
- [x] `/task add` を実装する。
- [x] `/task list` を実装する。
- [x] `/task done` を実装する。
- [x] `/task delete` を実装する。
- [x] AI tools: `taskList`, `taskCreate`, `taskUpdate`, `taskComplete`, `taskUpdateDeadline`, `taskDelete` を実装する。

## Phase 8: Google Calendar / Google API 連携

- [x] Google OAuth credential / token 保存パスを Java 版と合わせる。
- [x] Google Calendar API client wrapper を追加する。
- [x] `/schedule auth` を実装する。
- [x] `/schedule refresh-token` を実装する。
- [x] `/schedule list` を実装する。
- [x] `/schedule add` を実装する。
- [x] AI tools: `googleCalendarListEvents`, `googleCalendarListEventsForDate`, `googleCalendarCreateEvent` を実装する。
- [x] Google Tasks API client wrapper を追加する。
- [x] Calendar / Task の API エラーをユーザー向けに整形する。

## Phase 9: Reminder

- [x] `Reminder` / `ReminderType` を移植する。
- [x] reminder 用 DB schema を追加する。
- [x] `ReminderService` を移植する。
- [x] `/reminder add` を実装する。
- [x] `/reminder list` を実装する。
- [x] `/reminder delete` を実装する。
- [x] `ReminderJob` 相当の scheduler を実装する。
- [x] AI tools: `reminderCreate`, `reminderList` を実装する。

## Phase 10: Feed / RSS / Atom

- [x] `Feed`, `FeedItem`, `FeedFetchFailure` を移植する。
- [x] feed 用 DB schema を追加する。
- [x] RSS / Atom parser を選定して依存に追加する。
- [x] `FeedFetcher` を移植する。
- [x] `FeedService` を移植する。
- [x] `FeedUpdateService` を移植する。
- [x] `FeedSummaryService` を移植する。
- [x] `DefaultFeedArticlePageFetcher` 相当を実装する。
- [x] `/feed add` を実装する。
- [x] `/feed list` を実装する。
- [x] `/feed edit` を実装する。
- [x] `/feed delete` を実装する。
- [x] `/feed update` を実装する。
- [x] `/feed summary` を実装する。
- [x] `/feed item list` を実装する。
- [x] `/feed item summarize` を実装する。
- [x] 定期更新ジョブを実装する。
- [x] AI tools: `feedList`, `feedAdd`, `feedDelete`, `feedUpdate`, `feedSummarizeBriefing`, `feedSummarizeItem` を実装する。

## Phase 11: Daily Briefing

- [x] `BriefingContext` / `DailyBriefing` / `BriefingNarration` を移植する。
- [x] `BriefingService` を移植する。
- [x] `TemplateBriefingNarrator` を移植する。
- [x] `AiBriefingNarrator` を移植する。
- [x] `/briefing today` を実装する。
- [x] Calendar, Task, Reminder, Feed, Vector Document, Memory を briefing に統合する。
- [x] AI tool: `dailyBriefing` を実装する。

## Phase 12: URL Fetch と Web Search

- [x] `UrlValidator` を移植する。
- [x] `UrlContentFetchService` を移植する。
- [x] AI tool: `fetchUrlContent` を実装する。
- [x] Web search provider interface を追加する。
- [x] DuckDuckGo HTML provider を移植する。
- [x] Brave Search provider を移植する。
- [x] `WebPageFetcher` を移植する。
- [x] `WebPageExtractor` を移植する。
- [x] `WebSearchAggregator` を移植する。
- [x] `WebSearchQueryPlanner` を移植する。
- [x] `WebSearchOrchestrator` を移植する。
- [x] `/search` コマンドを実装する。
- [x] AI tool: `webSearch` を実装する。
- [x] Web search disabled / missing API key のエラーを Java 版に合わせる。

## Phase 13: Vector Document / RAG

- [x] embedding model 設定を追加する。
- [x] embedding client wrapper を追加する。
- [x] `OverlappingTokenTextSplitter` を移植する。
- [x] SQLite vector store schema を追加する。
- [x] cosine similarity 検索を実装する。
- [x] lexical prefilter / hybrid score を実装する。
- [x] source / docId / chunkId metadata を保存する。
- [x] `/embed add` を実装する。
- [x] `/embed search` を実装する。
- [x] `/embed list` を実装する。
- [x] `/embed delete` を実装する。
- [x] Async embedding job と終了確認を実装する。
- [x] AI tools: `vectorDocumentAdd`, `vectorDocumentSearch`, `vectorDocumentList`, `vectorDocumentDeleteByDocId`, `vectorDocumentDeleteBySource` を実装する。
- [x] chat / search / briefing へ RAG 結果を統合する。

## Phase 14: sqlite-vec 対応

- [x] Java 版 `sqlite-vec` の利用状況を再確認する。
- [x] Python では `sqlite-vec` Python package / extension / pure Python fallback のどれを使うか決める。
- [x] `rei.sqlite-vec.*` 設定を移植する。
- [x] extension auto-download が必要か判断する。
- [x] platform detection と cache-dir 方針を決める。
- [x] sqlite-vec 有効時と無効時の検索結果互換テストを追加する。

## Phase 15: Search Knowledge

- [x] `SearchKnowledgeService` を移植する。
- [x] vector search と web search の集約を実装する。
- [x] `/search QUERY` を Java 版と同等の表示にする。
- [x] search cancellation を実装する。
- [x] AI tool: `searchKnowledge` を実装する。

## Phase 16: Sound Notification

- [x] `SoundNotificationProperties` を移植する。
- [x] `SoundNotificationService` を移植する。
- [x] `ChatResponseNarrator` を移植する。
- [x] AI tool: `soundNotify` を実装する。
- [x] OS ごとの音声再生 / 通知 command を設定可能にする。
- [x] chat narration 完了時は command completion notification を抑制する。

## Phase 17: Bluesky

- [x] `BlueskyProperties` を移植する。
- [x] AT Protocol client wrapper を追加する。
- [x] `BlueskyPostService` を移植する。
- [x] `BlueskyReplyService` を移植する。
- [x] `BlueskyReplyConversationRepository` を移植する。
- [x] `BlueskyReplyStateRepository` を移植する。
- [x] `/bsky reply` を実装する。
- [x] `/bsky history-users` を実装する。
- [x] `/bsky history` を実装する。
- [x] reply scheduler を実装する。
- [x] AI tool: `blueskyPost` を実装する。

## Phase 18: Interest Discovery

- [x] `InterestProperties` を移植する。
- [x] `ConversationHistoryService` を移植する。
- [ ] `LlmInterestTopicExtractor` を移植する。
- [ ] `ConversationInterestService` を移植する。
- [ ] `InterestUpdateService` を移植する。
- [ ] `InterestDiscoveryJob` を移植する。
- [ ] `/interest list` を実装する。
- [ ] `/interest discover` を実装する。
- [ ] Web search / vector search / memory との統合を実装する。

## Phase 19: MCP

- [ ] Java 版 MCP stdio server 設定仕様を Python 版に移植する。
- [ ] `.rei/mcp-servers.json` 読み込みを実装する。
- [ ] Python LangChain agent へ MCP tools を登録する方法を決める。
- [ ] MCP server 起動 / 終了管理を実装する。
- [ ] MCP tool 実行エラーの表示を Java 版に寄せる。

## Phase 20: Scheduling / Background Jobs

- [ ] scheduler abstraction を追加する。
- [ ] feed update job を登録する。
- [ ] reminder job を登録する。
- [ ] interest discovery job を登録する。
- [ ] bluesky reply scheduler を登録する。
- [ ] job 有効/無効設定を application.yaml から読む。
- [ ] テストでは clock と scheduler を完全に fake 化する。

## Phase 21: Packaging / Distribution

- [ ] `pyproject.toml` の dependencies を機能ごとに整理する。
- [ ] optional dependencies を検討する。
- [ ] `rei` console script の起動を統合テストする。
- [ ] `README.md` を Java 版 README と同等の構成へ更新する。
- [ ] 移行ガイド: Java 版 `.rei` から Python 版 `.rei` への互換性を記載する。
- [ ] データ移行が必要な DB schema を整理する。

## Phase 22: Cross-Feature Regression

- [ ] 起動直後に `/help` が全コマンドを表示する。
- [ ] `/config init` 後に再起動して設定が反映される。
- [ ] chat が memory / RAG / tools を使える。
- [ ] briefing が Calendar / Task / Feed / Reminder / Vector Document を統合する。
- [ ] search が vector + web を統合する。
- [ ] 長時間 job 実行中の `/exit` 確認を実装する。
- [ ] 主要外部 API は recorded fixture または fake server で統合テストする。

## 推奨実装順

1. CLI dispatcher と config command。
2. `.rei/memory.db` と会話履歴永続化。
3. `/model` `/models` `/chat` の chat 周辺。
4. memory command と memory tools。
5. task / reminder のローカル永続化系。
6. feed と briefing。
7. url fetch / web search / search knowledge。
8. vector document / RAG。
9. Google Calendar / Google Tasks。
10. sound notification。
11. Bluesky。
12. Interest discovery。
13. MCP。
14. scheduler と全体統合。

## 各タスクの完了条件

- [ ] 失敗するユニットテストを先に追加している。
- [ ] 実装後に該当ユニットテストが通る。
- [ ] 影響範囲が広い場合は統合テストを追加している。
- [ ] `python -m unittest discover -s tests` が通る。
- [ ] README または `plan.md` の該当項目を更新している。
- [ ] 1 スライスごとにコミットしている。
