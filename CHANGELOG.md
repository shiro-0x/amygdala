# Changelog

形式は [Keep a Changelog](https://keepachangelog.com/ja/1.1.0/)、
バージョニングは [Semantic Versioning](https://semver.org/lang/ja/) に従う。
公開 API の定義は [docs/PUBLIC_API.md](./docs/PUBLIC_API.md)。

> **注 (バージョンリセット)**: 下記 0.1.0〜2.0.0 は初期構築セッション内の
> **開発履歴**。初回公開バージョンはオーナー判断で **0.0.1** にリセットした
> (中身は 2.0.0 の開発状態と機能的に同一 = バックエンド非依存・依存ゼロ)。
> 履歴は消さず保持する。0.x のため公開 API は未凍結(破壊的変更が minor で
> 起こりうる)。

## [Unreleased]

### Added
- `docs/RESEARCH.md`(日本語): 「AI における感情」の調査ノート。感情モデル
  3 系統(離散 / 次元 PAD / 評価 OCC・CPM)のサーベイ、LLM エージェントでの
  実装パターン、評価ベンチマーク(AttuneBench / MoodBench / BeliefShift /
  LoCoMo)とのギャップ分析、未決事項 #4 / #6 / #7 / #8 への判断材料と推奨、
  hersona 統合の設計案 S/M/L、実験設計 E1–E4、EU AI Act と情動的依存の整理。
  **実装変更なし**(判断材料の提示に留める)。README.md / README.ja.md から
  リンク。

---

## [0.0.1] - 2026-07-18

初回公開バージョン。機能は下記 2.0.0 の開発状態と同一:

- 喜怒哀楽+無の 5 値感情、関係性進行、現在の気分(二速力学)、二段ランク想起、
  STM 境界除外、プロンプト注入ブロック / JSON export(FR-6.5 出力規約込み)、
  hersona 並置ヘルパー `compose_system_prompt`
- **バックエンド非依存・実行時ハード依存ゼロ**(`Core` protocol の 3 メソッド。
  既定は `pip install amygdala[mnemosyne]`、任意バックエンドは
  `examples/custom_backend.py`)
- オプトイン: 感情相互作用 / milestone 自動検出 / recall 動的重み
- 110 テスト + CI(バックエンド非依存ジョブ含む)

---

以下は初期構築セッション内の開発履歴(公開前)。

## [2.0.0] - 2026-07-17

### Changed (BREAKING)
- **mnemosyne をハード依存から外した。** `pip install amygdala` は追加依存
  ゼロ(標準ライブラリのみ)でインストールされ、バックエンドは extra で選ぶ:
  - 既定バックエンドを使う → `pip install amygdala[mnemosyne]`
  - 任意バックエンド → `Core` アダプタを自作(`examples/custom_backend.py`)
  - **移行**: これまで `pip install amygdala` + `RealCore()` で動いていた
    コードは、`pip install amygdala[mnemosyne]` に変えるだけでそのまま動く
    (Python API・挙動は不変)。amygdala 本体の import・`InMemoryCore`・
    任意バックエンドは依存ゼロで動く。

### Notes
- CI にバックエンド非依存ジョブを追加(追加依存ゼロで install/import でき、
  かつ mnemosyne が入らないことを検証)。既存の test ジョブは
  `[dev,mnemosyne]` で contract test まで実行

## [1.4.0] - 2026-07-17

### Added
- **バックエンド非依存の明文化**: amygdala は mnemosyne 専用ではなく、
  `Core` Protocol(`remember` / `recall` / `triple_add` の 3 メソッド)を
  満たす任意の記憶基盤(ベクトル DB 等)に載る。`Core` を
  `@runtime_checkable` 化(`isinstance(x, Core)` 可)、`examples/custom_backend.py`
  にリファレンスアダプタ(mnemosyne ゼロで動作)を追加
- `RealCore` 未導入時の ImportError を改善(`pip install amygdala[mnemosyne]`
  と別バックエンド案を案内)。`[mnemosyne]` extra を追加

### Notes
- 既定の mnemosyne ハード依存はそのまま(解除は破壊的変更のためオーナー判断)

## [1.3.0] - 2026-07-17

### Added
- 未決事項 §10-5 の決定: hersona 連携を**トークンコストがかからない方向**で
  確定。`compose_system_prompt(persona_block, state_block)`(および
  `MemoryRouter.compose_system_prompt`)を追加し、性格+感情ブロックの並置を
  アプリ側コード(LLM 非依存)で行う。hersona skill(SKILL.md)には連携
  ロジックを入れないため、`/hersona` の毎ターン token コストは増えない

## [1.2.0] - 2026-07-17

### Added
- **milestone 自動検出(注入式)**: `MilestoneDetector = Callable[[str], list[str]]`
  を `MemoryRouter(milestone_detector=...)` に注入すると、背景ワーカが検出した
  節目ラベルを冪等トランザクション内で関係性へ追記する。失敗時は検出なしに
  フォールバック。参考実装 `examples/rule_milestone_detector.py`
- **感情間の相互作用(オプトイン)**: `synergy_and_antagonism`(快の相乗・
  快 vs 不快の相殺)/ `interaction_identity`(既定=無効)。
  `MemoryRouter(interaction=...)` に渡すと積分・関係更新の直前に適用
- **recall 重みの動的調整**: `recall(..., weights=...)` の per-call 上書きと、
  `MemoryRouter(weights_selector=lambda ctx: RerankWeights | None)` による
  コンテキスト依存の切替。決定順は 引数 > selector > router 既定

### Notes
- 未決事項の決定(オーナー判断): mood は相手別化せず全体で 1 つを維持
  (相手差分は関係性が担う)。DB スキーマ変更なし

## [1.1.0] - 2026-07-17

### Added
- FR-4.4(前半): 関係性の時間減衰。`RelationState.decay(ticks, rate)` /
  `RelationStore.decay`(原子的)/ `MemoryRouter.tick_relation(partner_id)`。
  既定率 0.01/tick(気分 0.1/turn の 1/10 — 感情・気分・関係の三速構成)。
  milestones は減衰しない。tick の単位(日・セッション等)は呼び出し側が定義

## [1.0.0] - 2026-07-17

### Added
- `docs/INTEGRATION.md` — hersona 並置規約の確定と統合実験
  (`benchmarks/eval_hersona_integration.py`)。persona_override_attack_ja
  (n=2)で state_block 並置による人格維持の劣化なしを確認(リリースゲート合格)
- 実験結果は全トランスクリプト込みで
  `benchmarks/results_hersona_integration/` に保存

### Changed
- v0.1 リリースゲート(P0/P1)全項目を消し込み、1.0.0 として確定

## [1.0.0rc1] - 2026-07-16

### Added
- `docs/PUBLIC_API.md` — 公開 API を semver 対象として確定
  (`tests/test_public_api.py` で `__all__` との整合を機械検証)
- 英語 README(`README.md`)。日本語版は `README.ja.md` へ
- `LICENSE`(MIT)、PyPI 公開用の pyproject メタデータ

## [0.4.0] - 2026-07-16

### Added
- `examples/rule_classifier.py` — 決定論的なキーワード分類器(依存ゼロ)
- `examples/llm_classifier.py` — Claude API + structured outputs 版
  (`anthropic` は必須依存に含めない)
- `examples/chat_loop.py` — 記録→気分→注入ブロック→想起の通しデモ

## [0.2.0] - 2026-07-16

### Added
- FR-5: 現在の気分 state(`mood_integrate` EMA 積分 / `mood_decay` ターン減衰 /
  永続化 / `MemoryRouter.mood()・set_mood()・reset_mood()・tick_mood()`)
- FR-6: `state_block` 注入ブロック(ja/en)+ `export_state` JSON export +
  `token_estimate`。FR-6.5 の prompt injection 昇格防止規約(テスト付き)
- FR-3.7: `benchmarks/eval_rerank.py` — 感情なしベースライン比較
  (recall@2 0.33 → 既定重み 1.00、レイテンシ同等。`benchmarks/results.json`)

## [0.1.0] - 2026-07-16

### Added
- `amygdala/` パッケージ構成と公開 API export
- FR-2.5: `partner_id` の永続化と recall 候補への復元
- FR-2.6: 感情ジョブの冪等適用(`processed_jobs` マーカ)
- FR-4.5: 関係性更新の原子化(並行更新で lost update なし)
- FR-3.5: 上流スコア正規化 + mnemosyne 実 SDK 契約テスト
- ワーカ耐障害性(例外境界 / 有界キュー / drain / `stats()` 可観測化)
- NFR-12: partner 単位 export/delete、孤児レコード清掃
- STM 境界の安全化(不正 ULID は fail-open)、ULID 生成の単調性
- テストスイート + GitHub Actions CI

### Changed
- 依存を `mnemosyne-memory>=3.12,<4` に固定(旧 AxDSan/mnemosyne から
  mnemosyne-oss/mnemosyne への移転に追従)。`fastembed` 直接依存を廃止し
  `embeddings` extra に整理
