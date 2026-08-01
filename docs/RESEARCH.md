# AI における感情 — 研究ノート

amygdala の設計判断を外部研究に照らして点検し、未決事項 (REQUIREMENTS.md §10)
に判断材料を与えるための調査文書。**この文書は実装を変更しない。**
結論を出したものは「決定」ではなく **「推奨 + 決めるために必要な情報」** として
書く(最終判断はオーナー)。

- 調査日: 2026-08-01
- 対象: amygdala 0.0.1 (機能的には開発版 2.0.0 と同一)
- 関連: [REQUIREMENTS.md](./REQUIREMENTS.md) / [INTEGRATION.md](./INTEGRATION.md) /
  [PUBLIC_API.md](./PUBLIC_API.md)

> **出典の検証レベルについて。** 本調査のネットワーク経路では arXiv / PLOS /
> ACM の本文取得が 403 で遮断されており、**査読本文まで読めたものは無い**。
> 記載した数値・主張は検索エンジンが返した要約およびアブストラクト相当の
> 記述に基づく。数値を実装の根拠にする前に、§11 の一次文献を直接当たること。
> 本文中では確度を次で示す: 【本文未読/要約】【広く定着した定説】。

---

## 0. 3 行サマリ

1. amygdala の「喜怒哀楽+無」は **離散カテゴリカルモデル**であり、研究の主流
   3 系統(離散 / 次元 / 評価)のうち最も実装が軽い側にいる。**今すぐ次元
   (PAD) や評価 (OCC/CPM) に乗り換える必要は無い**が、**接続点だけは今のうちに
   決めておく**のが安い(→ §6.1)。
2. 未決事項のうち **#8 (neutral の 3 分割) は「やる」側に研究的根拠がある**
   — LLM は感情ラベルは当てられるが「感情が無い/弱い」の不確実性を再現できず、
   neutral を系統的に過少/過大予測することが報告されている(→ §6.2)。
3. 最大の穴は **モデルではなく評価**。amygdala は「想起品質 (recall@2)」と
   「人格が壊れないこと」は測っているが、**「気分が応答に反映されたか」を一度も
   測っていない**。外部ベンチ (AttuneBench / MoodBench) はこの軸を持っており、
   ここを埋めるのが最も投資対効果が高い(→ §5, §8)。

---

## 1. 前提の整理 — 感情・気分・関係・人格の時間スケール

Scherer の情動状態の類型論【広く定着した定説】は、情動を持続時間と強度で
5 種に分ける:

| 類型 | 性質 | 持続 |
|---|---|---|
| Emotion (情動) | 事象評価に対する、同期した短い応答 | 秒〜分 |
| Mood (気分) | 原因が不明瞭・低強度・びまん性 | 時間〜日 |
| Interpersonal stance (対人的構え) | 特定相手への情動的位置取り(冷たい/温かい等) | 相互作用単位 |
| Attitude (態度) | 対象への情動を帯びた信念・選好 | 長期 |
| Personality trait (人格特性) | 安定した情動的傾性 | 最長 |

**amygdala の層構成はこの類型論とほぼ 1:1 で対応している。** これは設計上の
偶然ではなく、実装済みの「三速構成」が心理学側の区分と整合しているという
確認になる:

| Scherer | amygdala の実体 | 減衰率(既定) |
|---|---|---|
| Emotion | `Emotion` (記憶に固定、減衰しない) | — |
| Mood | `mood` (EMA 積分 + ターン減衰) | `DEFAULT_DECAY_RATE = 0.1` /ターン |
| Interpersonal stance | `RelationState` (affinity / trust) | `DEFAULT_RELATION_DECAY_RATE = 0.01` /tick |
| Attitude | (未実装。milestones が近いが減衰しない事実の集合) | — |
| Personality trait | **hersona 側**(静的 trait) | — |

**判断材料 1**: 「感情 = 速い / 気分 = 遅い / 関係 = 最も遅い」という 3 段の
桁分け(0.1 → 0.01)は、類型論の持続時間の順序と一致しており、**恣意的な
経験則ではなく理論的裏付けがある**と主張してよい。README / REQUIREMENTS に
この対応表を書けば、「重みが経験則」という現在の弱い表現を補強できる。

**判断材料 2**: 空いているのは **Attitude 層**(特定の話題・対象への持続的な
好悪)。現状 amygdala は「相手 (partner)」への構えは持つが、「物事」への態度は
持たない。長期ビジョンに入れるかどうかは未定でよいが、**穴として認識しておく**。

---

## 2. 感情モデルの 3 系統 — amygdala はどこにいるか

### 2.1 離散(カテゴリカル)モデル

- **Ekman 基本 6 感情** (anger / disgust / fear / happiness / sadness /
  surprise)。表情研究由来で、LLM/感情計算の実装で最も広く採用される
  【広く定着した定説】。EmoMAS など近年の LLM システムも一次感情集合として
  採用【本文未読/要約】。
- **Plutchik の感情の輪** 基本 8 感情 (joy / trust / fear / surprise /
  sadness / disgust / anger / anticipation) を円環配置し、隣接の合成で
  二次感情を作る【広く定着した定説】。
- **喜怒哀楽** 日本語圏の慣用的 4 分類。学術的な基本感情説ではなく**文化的
  語彙**。

**Ekman の普遍性には反証がある。** 京都大学の研究は、日本人の基本 6 感情の
表情がエクマン理論とは異なり、幸福と驚き以外は写真条件とシナリオ条件で
かなり異なることを実証している【本文未読/要約】。基本感情説一般への批判
(研究者によって基本感情の数が違う / 同じ刺激でも受け取り方が違う)も定説
【広く定着した定説】。

> **amygdala への含意**: 「Ekman 6 じゃないから非科学的」という批判は成立
> しない。**どの離散集合も普遍的な正解ではない**。喜怒哀楽+無を選んだこと
> 自体は、日本語話者向けキャラクター表現という用途に対しては妥当な設計判断。
> ただし **fear / surprise / disgust を持たないコスト**は自覚すべき(→ §2.4)。

### 2.2 次元モデル (PAD / VAD)

Mehrabian の **PAD** は情動を 3 次元の連続空間に置く【広く定着した定説】:

- **Pleasure (Valence)**: 快 — 不快
- **Arousal (Activation)**: 生理的活動・心理的覚醒の水準
- **Dominance**: 環境や他者を統制している感覚 — されている感覚

**離散 → 次元のマッピングは部分的にしか信頼できない。** 実証研究では
**pleasure 次元については大域的で信頼できるマッピングが得られる一方、
arousal と dominance の正確な位置づけは被験者内デザインでの個人別
キャリブレーションを要する**と報告されている【本文未読/要約】。

> **amygdala への含意**: 「喜怒哀楽 → PAD」変換関数を提供する場合、
> **pleasure 軸(valence)だけは自信を持って出せるが、arousal / dominance は
> 出せない**。これは未決事項 #4 の答えに直結する(→ §6.1)。

### 2.3 評価(appraisal)モデル

- **OCC** (Ortony, Clore & Collins): 事象・行為者・対象への認知的評価から
  適切な情動応答を決定する【広く定着した定説】。
- **Scherer CPM** (Component Process Model): 情動を固定ラベルではなく
  **評価から立ち上がる動的過程**とみなす。評価は 4 つの主要チェックに
  構成される —
  **Relevance**(新規性・快/不快・目標関連性)、
  **Implication**(原因・予期性・帰結・目標促進性・緊急性)、
  **Coping potential**(統制・適応・対処可能性)、
  **Normative significance**(自己概念・社会規範との適合)
  【本文未読/要約: CPM-MultiAgent 論文の記述による】。

評価モデルの強みは **「同じ出来事でも、その個体の目標・規範・対処可能性に
よって別の感情になる」を説明できる**こと。これはキャラクター性(=人格ごとに
同じ発言への反応が変わる)を扱う上で本質的。

> **amygdala への含意**: 現行の `classifier: Callable[[str], Emotion]` は
> **テキスト → 感情の直接写像**であり、評価過程を持たない。つまり
> **「誰が」その出来事を経験したかで感情が変わらない**。これが hersona 連携で
> 最も大きな理論的欠落(→ §7)。

### 2.4 比較と amygdala の位置

| | 離散 | 次元 (PAD) | 評価 (OCC/CPM) |
|---|---|---|---|
| 実装コスト | 低 | 低〜中 | **高**(LLM 呼び出しが増える) |
| 表情マッピング | **容易**(キー対応) | 変換が要る | 感情への還元が要る |
| 個体差の表現 | 弱い | 弱い | **強い** |
| 混合感情 | 弱い(多くは単一ラベル) | 中 | 強い |
| 相互運用性 | 集合が違うと壊れる | **高い**(共通空間) | 低い |
| LLM との相性 | 高い(ラベル出力) | 中(数値較正が難しい) | 高い(推論を言語化できる) |

**amygdala の実際の位置は「離散だが多値・連続強度」** — `Emotion` は 4 軸
それぞれ 0.0–1.0 の連続値を同時に持てるため、単一ラベルの離散モデルよりは
表現力がある(混合感情を表せる)。これは CPM 系が求める「複数の感情が
異なる強度で共存し、ターンをまたいで発展する」という要件を、**構造としては
既に満たしている**【本文未読/要約: CPM-MultiAgent の設計要件との照合】。

**欠けている軸の実務コスト**:

| 欠けている感情 | 実務上の困りごと | 現状の代替 |
|---|---|---|
| fear (恐/不安) | 不安・怯えを表現できない。`menhera` / `socially_anxious` 系人格と相性が悪い | sorrow で近似(意味がずれる) |
| surprise (驚) | 「驚き」は表情マッピングで需要が大きい(Live2D の標準キーに存在) | 表現不能 |
| disgust (嫌悪) | 拒否感を anger で代用すると関係性が過剰に悪化する | anger で近似 |
| arousal (覚醒度) | 「静かな喜び」と「はしゃぐ喜び」を区別できない | intensity で部分的に代替 |

**判断材料 3**: 4 軸 → 6 軸以上への拡張は **DB スキーマ・`AXES`・
`to_list()`/`from_list()` の破壊的変更**になる(公開 API は 0.x なので minor で
可能だが、既存 DB のマイグレーションが要る)。**拡張するなら早いほうが安い。**
一方 arousal の追加は破壊的でなく、`Emotion` に独立軸を足すだけで済む可能性が
ある(強度と直交する概念なので `intensity()` の意味を変えずに済む)。

---

## 3. LLM エージェントにおける感情の実装パターン (2023–2026)

### 3.1 パターン分類

調査した実装は 4 つに分かれる。

| # | パターン | 状態の置き場所 | 代表 |
|---|---|---|---|
| P1 | プロンプト内蔵 | 無し(LLM の文脈依存) | 素の role-play プロンプト |
| P2 | **外部状態機械** | アプリ側の数値状態 | **amygdala**、Open-LLM-VTuber 系 |
| P3 | 評価チェーン | LLM に評価を言語化させて更新 | Chain-of-Emotion, CPM-MultiAgent |
| P4 | 学習ベース | モデル重み | Personality-affected Emotion Generation |

### 3.2 主要な知見

**(a) 明示的な感情状態を持つほうが良い、という報告がある。**
Croissant らの **Chain-of-Emotion** アーキテクチャ(心理学的評価研究に基づく
ゲーム内感情シミュレーション)は、対照となる LLM アーキテクチャに対して
ユーザ体験指標・内容分析指標の広い範囲で上回ったと報告されている
(arXiv 2309.05076 / PLOS ONE 2024)【本文未読/要約】。
→ **P1(プロンプトに丸投げ)より P2/P3 が良い**という方向の証拠。amygdala が
P2 を採っていること自体は支持される。

**(b) 評価 (appraisal) を挟むと個体差が出せる。**
CPM-MultiAgent は CPM の 4 チェックをそれぞれ別エージェントに担当させ、
出力を統合して感情を更新する。**感情を「漸進的で多次元の状態」として扱い、
複数感情の共存とターンをまたぐ発展を許す**【本文未読/要約】。
→ amygdala の `Emotion` はこの「多次元・共存」の器を既に持つ。足りないのは
**評価過程そのもの**。

**(c) 人格は「感情遷移の重み」としてモデル化できる。**
Personality-affected Emotion Generation (TOIS 2024) は、**人格を気分遷移過程の
遷移重みとしてモデル化**し、PELD (Personality EmotionLines Dataset) 上で
BERT-base 比 **macro-F1 +13% / weighted-F1 +5%** を報告【本文未読/要約】。
先行の ACL-IJCNLP 2021 版では、**システムの感情は直前の感情から遷移し、
遷移は文脈によって駆動され、指定された人格特性によって変調される**という
定式化【本文未読/要約】。
→ **これが hersona × amygdala 統合の理論的な設計図そのもの**(→ §7)。

**(d) Big Five は情動ダイナミクスのパラメータに効く。**
神経症傾向 (Neuroticism) が高いほど負の情動反応が**異常に長く持続する**
【広く定着した定説】。valence と arousal の減衰速度には 10 倍の差
(半減期 valence 12.3 秒 / arousal 1.2 秒)という報告もある【本文未読/要約:
数値は要一次確認】。減衰の実装は線形・指数・対数・tanh 型が使われる
【本文未読/要約】。
→ amygdala は **指数減衰** `(1-rate)^turns` を採用しており主流の一つ。
**人格ごとに `rate` を変える**のは研究的に自然な拡張(→ §7.3)。

**(e) LLM は感情ラベルは当てるが、不確実性を再現できない。**
「LLMs Capture Emotion Labels, Not Emotion Uncertainty」は、ゼロショット LLM は
人間アノテータとのエントロピー相関が統計的に有意ではあるが**人間のラベル
ばらつきの代理として使うには弱すぎる**とし、**GPT-5.4-mini / Claude Haiku 4.5 /
Llama 3.1 8B は系統的な負感情バイアスを持ち neutral を過少予測、Qwen3-8B は
逆に neutral を過大予測**すると報告。等調回帰などの事後較正で分布ギャップを
8–14% 縮められる【本文未読/要約】。
→ **未決事項 #8 に直撃する知見**(→ §6.2)。また `examples/llm_classifier.py`
利用時の既知バイアスとして文書化すべき。

**(f) 感情は LLM エージェント間で伝播する。** 群衆シミュレーションで
**emergent emotional contagion**(創発的感情伝染)が観測されている
【本文未読/要約】。
→ amygdala は現状 1 キャラ 1 mood。多人数化(長期ビジョンの関係ネットワーク)
に進む場合は伝染が副作用として出る可能性がある、という予告として有用。

---

## 4. amygdala の設計を研究に照らす — 妥当なもの / 弱いもの

| amygdala の設計 | 研究的評価 | 根拠 |
|---|---|---|
| 三速構成(感情/気分/関係) | **妥当** | Scherer の類型論と 1:1(§1) |
| 多値連続 `Emotion`(混合感情可) | **妥当** | CPM 系が要求する「共存・漸進」を満たす(§3.2b) |
| 指数減衰 | **妥当** | 主流手法の一つ(§3.2d) |
| EMA による気分積分 | **妥当**(ただし α=0.3 の根拠は無い) | 二速力学は一般的。値は未検証 |
| **感情強度 = salience で想起を上位化** | **強い裏付けあり** | §4.1 |
| 外部状態機械 (P2) | **支持される** | Chain-of-Emotion の対照実験(§3.2a) |
| 喜怒哀楽+無(4+1 軸) | **可**(普遍的正解は存在しない)。ただし fear/surprise 欠落のコストは実在 | §2.1, §2.4 |
| **classifier がテキスト→感情の直接写像** | **弱い**。評価過程が無く個体差が出ない | §2.3, §7 |
| **mood が想起に影響しない** | **穴**。mood-congruent recall が未実装 | §4.2 |
| neutral の意味が多重定義 | **弱い** | §6.2 |

### 4.1 「感情強度で想起を上位化」は心理学的に正しい

`rerank.py` の感情項は **emotional salience**(快不快ではなく、強く動いた
体験ほど思い出しやすい)として定義されている。これは記憶研究の定説と一致する:

- 情動的覚醒は記憶の貯蔵を促進し、**重要な体験を選択的に長期記憶として残す**
  【広く定着した定説】。
- 副腎ストレスホルモン(エピネフリン/コルチコステロン)が長期記憶の固定化を
  調節し、**扁桃体は記憶自体を保持しないが海馬等との相互作用を通じて情動的
  material の記憶に影響する**【広く定着した定説】。
- 抑うつでない個体では **正・負の情報がどちらも中立情報より良く想起される
  (一般的な情動的顕著性効果)**【広く定着した定説】。

> つまり `weights.emotion * emo.intensity()` で **喜も怒も同じ重みで上位化する**
> という現行仕様は、**「怒りも思い出しやすい」という意味で心理学的に正しい**。
> リポジトリ名が amygdala(扁桃体)であることも、この機構に照らすと適切
> — 扁桃体は記憶を保持せず、情動により記憶の固定化を**調節**する器官だから。
> **この段落は README / REQUIREMENTS に引用できる強い正当化**である。

### 4.2 逆に、実装されていない機構: mood-congruent recall

**気分一致効果 (mood-congruent memory)**: 人は**現在の気分と一致する記憶を
想起しやすい**。ポジティブな気分では良い出来事を、ネガティブな気分では
悪い出来事を思い出しやすい【広く定着した定説】。ただし強いバイアスが
再現されるのは主に**抑うつ気分**で、非抑うつ者では一般的な情動的顕著性効果
または positivity bias になる【広く定着した定説】。

**現行 amygdala は `mood` を `rerank` に一切渡していない**
(`rerank(candidates, emotions, ctx, k, weights)` の `ctx` は `partner_id` と
`stm_oldest_id` のみ)。つまり **「落ち込んでいるときに嫌な記憶ばかり思い出す」
が起きない**。キャラクター表現としてはこれは大きな欠損 — 気分の一貫性が
記憶想起に波及しないため、mood は「トーンの飾り」に留まっている。

**判断材料 4**: これは **`RerankWeights` に軸を 1 本足すだけで実装できる**
(mood と候補記憶の感情ベクトルのコサイン類似度 or 内積を第 5 項にする)。
既存の `weights_selector=` / `recall(..., weights=...)` の枠組みに乗る。
研究的裏付けが最も強く、実装コストが最も低い改良候補。
**ただし非抑うつ者では効果が弱いという知見があるため、既定は 0.0(オプトイン)
にして「病んだキャラ」用の重みプリセットとして出すのが安全。**

---

## 5. 評価の現状 — 外部ベンチとのギャップ

### 5.1 外部ベンチマークが測っているもの

| ベンチ | 測るもの | 指標 |
|---|---|---|
| **AttuneBench** (2026) | 会話上の観察可能な感情知能: 感情手がかりの認識、**ターンをまたぐ気分変化の追跡**、トーン較正、フィードバック適応 | 実人間との複数ターン会話 200 件、**PANAS 気分軌跡**注釈、observed-vs-preferred 判定、ペア比較、人手編集リファレンス【本文未読/要約】 |
| **MoodBench 1.0** | 情動的伴走対話: 基礎(言語能力) / 感情能力 / **伴走性(記憶・パーソナライズ)** / 安全閾値 | **BEL**(基準情動水準) / **ETV**(情動軌跡ボラティリティ) / **ECP**(情動重心位置)。感情状態遷移を 1 次マルコフ過程としてモデル化【本文未読/要約】 |
| **BeliefShift** | 多セッションでの信念の一貫性・ドリフト | BRA / DCS / CRR / ESI【本文未読/要約】 |
| **LoCoMo** | 超長期会話記憶の活用と一貫性 | 【本文未読/要約】 |

**AttuneBench の失敗モード報告が重要**: **ターンをまたぐドリフト**、話題と
参加者プロファイルへの感度、**ユーザのニーズを認識できることと適切に応答
できることのギャップ**【本文未読/要約】。**MoodBench の結論**: 基礎能力と
中核的感情能力は相関するが、**パーソナライズされた伴走性が現行システムの
ボトルネック**【本文未読/要約】。

### 5.2 amygdala が測っているもの / いないもの

| 軸 | 現状 | 場所 |
|---|---|---|
| 想起品質 | **測っている** (baseline recall@2 0.33 → 既定重み 1.00) | `benchmarks/eval_rerank.py` |
| 人格維持への非劣化 | **測っている** (n=6/n=4、maintenance / mean score / lock resistance) | `benchmarks/eval_hersona_integration.py` |
| トークンコスト | **測っている** (+約 100 tok/ターン) | INTEGRATION.md |
| **気分が応答に反映されたか** | **測っていない** | — |
| **気分の一貫性・ドリフト** | **測っていない** | — |
| **関係性進行が応答に反映されたか** | **測っていない** | — |
| **感情推定の精度** | **測っていない** | — |

INTEGRATION.md 自身が制約として認めている:
> 表層スコアラ(catchphrase / 語尾)による測定であり、「感情がトーンに
> 反映されたか」自体は採点していない

**判断材料 5**: これが最大のギャップ。amygdala は「感情層を足しても壊れない」
ことは示したが、**「感情層を足すと良くなる」ことをまだ一度も示していない**。
外部ベンチは既に BEL/ETV/ECP のような軌跡指標を持っており、**指標は借りられる**
(データセットは日本語キャラ用途に合わないので自作が要る)。→ §8 に実験設計。

---

## 6. 未決事項への回答(判断材料 + 推奨)

### 6.1 OQ#4 — OCC / PAD マッピングの提供時期

**現状の記述**: 「相互運用の需要が出るまで保留」。

**新しい判断材料**:

1. **PAD の 3 次元は同格ではない。** 離散 → PAD のマッピングは
   **pleasure 次元については大域的で信頼できるが、arousal / dominance は
   個人別キャリブレーションを要する**【本文未読/要約】。
2. **喜怒哀楽から dominance は原理的に出せない。** dominance は「環境や他者を
   統制している感覚」であり、amygdala の 4 軸のどれにも情報が無い。
   anger は高 dominance、sorrow/fear は低 dominance という定型的な対応は
   あるが、これは**マッピングではなく決め打ち**になる。
3. **表現レイヤーは PAD を必要としていない。** Open-LLM-VTuber の `emotionMap`
   は **離散キー → Live2D 表情 ID** の辞書
   (例: `"neutral": "f01", "anger": "f03", "joy": "f04", "sadness": "f02",
   "surprise": "f04"`)であり、LLM 応答から `[joy]` `[sad]` 等のタグを正規表現で
   抽出して表情パラメータへ流す方式【本文未読/要約】。**PAD 空間は経由しない。**

**推奨: 部分提供にとどめる。**

| 出すもの | 出す理由 | 出さないもの | 出さない理由 |
|---|---|---|---|
| `valence` (= (joy+pleasure) − (anger+sorrow) を [-1,1] に正規化) | pleasure 次元のマッピングは信頼できる。相互運用の 8 割はこれで足りる | `arousal` | 個人別較正が要る。強度 `intensity()` で代替できてしまう |
| `dominant` の離散キー(既に `export_state` にある) | 表現レイヤーが実際に求めているのはこれ | `dominance` | 4 軸に情報が無い。出すと嘘になる |

- **具体的な提案**: `export_state()` の戻り値に `"valence": float` を足す
  (**非破壊的追加**)。ドキュメントに「PAD の P 次元のみを提供する。A/D は
  原理的に導出できないため提供しない」と明記する。
- **OCC マッピングは提供しない**ことを推奨。OCC は評価モデルであり、
  「出来事の何を評価したか」の情報が無い amygdala からは復元できない。
  OCC が欲しい利用者は §7 の appraisal 層を自前で持つべき。
- **決めるために必要な追加情報**: 実際に「PAD で寄越せ」という要求が
  1 件でも来たか。来ていないなら valence の追加すら急がない。

### 6.2 OQ#8 — `neutral` を「未推定 / 中立 / 低感情」の 3 状態に分けるか

**現状の記述**: 分けるかどうか未決。

**現状のコードは既に意味が多重化している**(ここが問題の核):

| 場所 | `neutral = 1.0` の意味 |
|---|---|
| `Emotion.neutral_default()` | **未推定**(背景ワーカ完了前) |
| `Emotion.from_dict({})` | **未推定** |
| `Emotion.from_dict({"joy": 0.5})` | neutral は 0 起点 = **「感情が動いた」と分かっている** |
| `mood.py` の `_with_derived_neutral` | **導出値** `1 - intensity`。未推定と平静を区別しない(docstring に明記済み) |

つまり **記憶単位では neutral が状態フラグ、mood では導出値**という二重構造に
なっている。docstring では説明されているが、外から見ると同じ `neutral` フィールドが
別物である。

**新しい判断材料**:

1. **LLM 分類器は neutral を正しく出せない。** 主要モデルに系統的バイアスが
   あり、負感情バイアスで **neutral を過少予測**するモデル群
   (GPT-5.4-mini / Claude Haiku 4.5 / Llama 3.1 8B)と、**neutral を過大予測**
   するモデル (Qwen3-8B) に分かれる【本文未読/要約】。
   → **「classifier が neutral を返した」を「本当に平静だった」と解釈するのは
   危険**。分類器の癖であって世界の性質ではない。
2. **LLM は不確実性を再現できない。** 人間のラベルばらつきの代理としては
   弱すぎる【本文未読/要約】。→ 「自信が無い」を classifier に自己申告させても
   信用できない。
3. **RLHF が中立検出を壊しうる。** 情動的に魅力的な出力を報酬とする目的関数が、
   中立状態検出を要する用途でモデルを不安定にする【本文未読/要約】。

**推奨: 3 分割はするが、`neutral` 軸は分割しない。**

理由: 「未推定」は**感情の性質ではなくジョブの状態**であり、感情ベクトルの
軸にすると `intensity()` / EMA / 減衰のすべてに意味の曖昧さが漏れる
(現に mood 側で導出値に潰す必要が生じている)。

| 分けたい 3 状態 | 置き場所(推奨) |
|---|---|
| **未推定** | `Emotion` の外。`EmotionStore` の行の有無 / `estimated_at` 列 / 既存の `processed_jobs` マーカで表す。API としては `Emotion` か `None` を返すアクセサを足す |
| **中立**(推定済みで、感情が動いていない) | `neutral` 軸の高い値。現行どおり |
| **低感情**(推定済みで、弱く動いた) | `intensity()` が小さい状態。現行の `is_neutral(threshold)` で既に区別可能 |

- **利点**: 破壊的変更なし。`Emotion` の軸数・`AXES`・シリアライズ形が不変。
- **合わせて必要な文書化**: `examples/llm_classifier.py` に
  **「モデルごとに neutral の出方が系統的に偏る。用途に合わせて閾値較正を
  すること。等調回帰などの事後較正で分布ギャップを 8–14% 縮められるという
  報告がある」**旨の注意を書く【本文未読/要約: 数値は一次確認してから記載】。
- **決めるために必要な追加情報**: `rule_classifier` と `llm_classifier` で
  同じ入力に対する neutral 率を実測する(小さいスクリプトで足りる)。
  乖離が大きければ較正の必要性が数字で示せる。

### 6.3 OQ#6 — 非同期ジョブを best-effort に留めるか、永続キューにするか

**研究側からの入力は薄い**(これは工学判断)。ただし §1 の時間スケール論から
**判断の枠組みは出せる**:

- 失われるのは **Emotion(速い層、記憶に固定)** の推定結果。
- 失われることで壊れるのは **mood(遅い層)への積分 1 回分**と
  **relation(最も遅い層)への寄与 1 回分**。
- mood は減衰率 0.1/ターンなので、**1 件の欠落は約 10 ターンで消える**。
  relation は 0.01/tick なので **1 件の欠落は約 100 tick 残る**。

> **つまり損失の非対称性がある**: 気分は自然に回復するが、**関係性の履歴には
> 恒久的な欠損が残る**(affinity/trust は積算値で、減衰はするが「本来あるべき
> 値」には戻らない)。

**推奨: 全面的な永続キューは不要。関係性への寄与だけ耐久化する。**

| 案 | コスト | 効果 | 評価 |
|---|---|---|---|
| A. 現状維持 (best-effort) | 0 | — | 気分だけを見るなら十分 |
| B. **未処理ジョブの記憶 ID だけを DB に落とす**(起動時に再投入) | 小(既存 sqlite に 1 テーブル) | 関係性の欠損を解消 | **推奨** |
| C. 外部永続キュー (Redis 等) | 大(依存ゼロの設計方針に反する) | B と同等 | **不採用**。2.0 でハード依存を外した方針と衝突 |

- 案 B は「依存ゼロ」を壊さない(sqlite は標準ライブラリ)。
- **決めるために必要な追加情報**: 実運用でプロセスが落ちる頻度。
  デスクトップ常駐アプリ(VTuber 用途)なら落ちる。サーバ常駐なら稀。
  **想定デプロイ形態が決まるまでは A のままで良い。**

### 6.4 OQ#7 — 記憶削除時に過去の関係性更新を再計算するか

**判断材料**: §6.3 と同じ非対称性が効く。関係性は積算値なので、
**削除された記憶の寄与は自動的には消えない**。「忘れたのに好感度は残る」は
キャラクター表現としては**必ずしも不自然ではない**(人間もそう)。

- **推奨: 再計算しない。ただし「そういう仕様である」と明記する。**
  「体験の詳細は忘れても、その体験が関係性に与えた影響は残る」は
  **心理学的に擁護可能な仕様**であり、イベントログ全保持のコストを払う
  価値は薄い。
- **例外**: GDPR 的な削除要求 (NFR-12 の partner 単位 delete) は
  **関係性レコードごと消す**ので既に対応済み。個別記憶の削除で関係性を
  巻き戻す需要は、プライバシー要件ではなく表現要件。
- **決めるために必要な追加情報**: 「特定の記憶だけ消して関係性も巻き戻したい」
  というユースケースが実在するか。無ければ **決定「再計算しない」で閉じてよい**。

### 6.5 未決事項の総括表

| # | 論点 | 推奨 | 破壊的変更 | 急ぎ度 |
|---|---|---|---|---|
| 4 | OCC/PAD | **valence のみ提供**。arousal/dominance/OCC は提供しない | 無(追加のみ) | 低(需要待ちで可) |
| 6 | 永続キュー | 案 B(sqlite に未処理 ID)。**当面は現状維持で可** | 無 | 低〜中(デプロイ形態次第) |
| 7 | 削除時の再計算 | **しない**。仕様として明記 | 無 | 低(文書化のみ) |
| 8 | neutral 3 分割 | **分けるが `neutral` 軸は分割しない**。未推定は store 層へ | 無 | 中(分類器の較正文書は今すぐ書ける) |
| — | mood-congruent recall (新規、§4.2) | **オプトインで追加**。研究的裏付けが最も強い | 無(重み追加) | **高** |
| — | fear/surprise 軸の追加 (§2.4) | **判断が要る**。やるなら早いほど安い | **有** | 判断待ち |

---

## 7. hersona × amygdala 統合の研究

### 7.1 いま決まっていること / いないこと

INTEGRATION.md で **並置規約**(hersona ブロック → 空行 → amygdala ブロック、
順序固定、amygdala ブロックは自己完結、毎ターン再生成可)と、
**人格維持を劣化させないこと**(n=6/n=4 の実験)は確定済み。

**決まっていないのは中身の相互作用**: 現状の統合は **テキストの並置のみ**で、
**人格が感情に影響しない / 感情が人格の表出に影響しない**。長期ビジョンの
「感情が persona の『気分』に影響」は未着手。

### 7.2 研究が示す統合の形 — 「人格 = 感情遷移の重み」

TOIS 2024 / ACL-IJCNLP 2021 の定式化【本文未読/要約】が、そのまま設計図になる:

> システムの感情は**直前の感情から遷移**し、遷移は**文脈によって駆動**され、
> **指定された人格特性によって変調**される。人格は**気分遷移過程の遷移重み**
> としてモデル化される。

amygdala の既存構造に写すと、**変調点は 3 つしかない**:

```
classifier(text) → Emotion        ← ① 感情の出やすさ(人格が反応を変える)
    ↓ interaction(emo)             ← ② 軸間結合(人格が混合の仕方を変える)
    ↓ mood.integrate(mood, emo, α) ← ③a 積分の速さ(人格が影響されやすさを変える)
    ↓ mood.decay(mood, turns, rate)← ③b 減衰の速さ(人格が引きずりやすさを変える)
    ↓ relation.apply_emotion(weight)← ④ 関係性の動きやすさ
```

**重要**: ①〜④ はすべて **既に差し替え可能な口が空いている**
(`classifier=`, `interaction=`, `alpha`, `rate`, `weight`)。つまり
**統合は amygdala 本体の変更をほぼ必要としない** — 必要なのは
**hersona 属性 → これらのパラメータ** への写像を定義することだけ。

### 7.3 具体的な写像の設計案

hersona の属性 YAML が持つフィールドのうち、感情パラメータに写せるもの:

| hersona フィールド | 写す先 | 根拠 |
|---|---|---|
| `weight_dimension` (none/mild/moderate/strong) + `typical_value_range` | ③b `decay rate` の強弱 | 属性が強いほど感情が長引く |
| `core_traits` (例: `素直になれない`, `照れ隠し`) | ① classifier の変調 | 評価モデルの「自己概念・規範チェック」に相当 |
| `catchphrases[].when` (例: `好意・感謝・心配を向けられ、それを認めるのが照れくさいとき`) | **① の評価条件そのもの** | **既に「どういう感情状況で出るか」が書かれている** |
| `tags` (例: `ギャップ`, `対人関係`) | ④ relation weight | 対人関係タグを持つ属性は関係性が動きやすい |
| `conflicts_with` / `compatible_archetypes` | ② interaction | 属性の組み合わせで軸間結合を変える |

**特筆すべき発見**: `catchphrases[].when` は**既に感情トリガ条件の自然言語
記述**になっている(`tsundere.yaml` の例: 「好意・感謝・心配を向けられ、
それを認めるのが照れくさいとき」)。これは 355 属性ぶんの**評価ルールの
既存資産**であり、CPM の Relevance / Normative significance チェックに
相当する情報を人手で書いた辞書として使える。**新規に appraisal 辞書を作る
必要はない。**

**神経症傾向の知見の適用**: 神経症傾向が高いほど負の情動反応が異常に長く
持続する【広く定着した定説】。hersona には Big Five は無いが、**近い属性は
存在する** — `menhera` / `socially_anxious` / `pessimist` / `crybaby` /
`drama_queen`。これらに **負感情側の `decay rate` を下げる**(引きずる)、
逆に `laid_back` / `optimist` / `deadpan` / `stoic` は上げる、という
写像は研究と整合する。

### 7.4 統合の 3 案(コスト順)

| 案 | 内容 | 実装場所 | コスト | 毎ターン token 増 |
|---|---|---|---|---|
| **S**(小) | 属性名 → `(alpha, decay_rate, relation_weight)` の**静的テーブル**を持つアダプタ。amygdala/hersona 双方に依存しない第 3 のパッケージ or examples/ | `examples/hersona_profile.py` | 小 | **0** |
| **M**(中) | 上記 + `core_traits` / `catchphrases[].when` を classifier のプロンプトに注入して**人格つき感情推定**をする | classifier の差し替えのみ | 中(LLM 呼び出しの入力が増える) | **0**(背景ワーカ内なので会話コストではない) |
| **L**(大) | CPM の 4 チェックを段階的に評価する appraisal chain を classifier として実装 | 同上 | 大(LLM 呼び出しが 1 体験あたり複数回) | **0**(同上) |

**推奨: 案 S から始め、S の効果を測ってから M。**

- **決定的な利点**: ①〜④ の変調はすべて **`remember()` 側 = 背景ワーカ内**で
  起こる。**会話ターンの token コストは 1 も増えない**(OQ#5 で確定した
  「トークンコストをかけない」方針と完全に整合)。
- 案 S は **hersona 属性名の文字列だけ**を入力とするので、依存ゼロを保てる
  (hersona を import しない。属性名は利用者が渡す)。
- **決めるために必要な追加情報**: 案 S の効果が測れるか。→ §8 の E4 が
  そのための実験設計。

### 7.5 逆向き — 感情が人格表出に影響する経路

現状は片方向(人格 → 感情)しか設計していないが、**逆向きも存在しうる**:
「怒っているときは語尾が荒くなる」「落ち込むと catchphrase が出なくなる」。

これは **hersona 側の責務**(`response_style_directive` の拡張)であり、
amygdala は既に `state_block` で気分を渡している。**追加実装は不要で、
hersona の SKILL.md 側の指示文の問題**。ただし hersona の CLAUDE.md は
「毎ターン token コスト」を強く警戒しているため、**directive を増やすのは
慎重に**。§8 の E1 で「今の state_block だけでどこまで反映されるか」を
測ってから判断すべき。

---

## 8. 実験設計(提案・未実装)

すべて **既存の `benchmarks/` の枠組み**(claude CLI headless + 決定論的
スコアラ + 全 run の JSON 保存)に乗せる前提。

### E1 — 気分追従性 (mood responsiveness)

- **問い**: `state_block` の気分値を変えると、応答は実際に変わるか。
- **仮説**: 変わる。ただし強度の解像度は粗く、`joy=0.3` と `joy=0.6` は
  区別されない(AttuneBench の「認識できることと適切に応答できることのギャップ」
  に対応)。
- **条件**: 同一 hersona ブレンド・同一ユーザ発話に対し、`state_block` の
  気分だけを 5 条件 (neutral / joy=0.3 / joy=0.8 / anger=0.8 / sorrow=0.8) で振る。
- **指標**:
  - 決定論的: 語尾・catchphrase 出現率の条件間差(hersona の既存スコアラ)
  - LLM-judge: 「この応答の感情は?」を別モデルに 5 軸で推定させ、
    **注入した気分ベクトルとのコサイン類似度**(= 追従率)
- **n**: 5 条件 × 10 発話 = 50 run
- **合格基準**: 追従率が neutral 条件比で有意に上がる。かつ
  **強度 0.3 と 0.8 が区別される**(区別されなければ、`state_block` は
  数値ではなく語彙(「やや嬉しい/とても嬉しい」)で出すべきという結論になる)
- **この実験だけで得られる意思決定**: `_fmt_axes` が数値を出す現行仕様の是非。

### E2 — 気分の一貫性とドリフト

- **問い**: 長い会話で気分は理屈どおりに動くか(暴走・貼り付きが無いか)。
- **仮説**: `integrate` の α=0.3 は直近体験に敏感すぎて、**単発の強い体験で
  気分が張り付く**可能性がある。
- **方法**: 20〜30 ターンの台本会話を流し、各ターンで `mood` を記録。
  MoodBench の軌跡指標を借りる:
  - **BEL 相当**: 会話全体の平均気分水準
  - **ETV 相当**: 気分軌跡のボラティリティ(ターン間差分の標準偏差)
  - **ECP 相当**: 4 軸空間での重心位置
- **条件**: α ∈ {0.1, 0.3, 0.5}、decay rate ∈ {0.05, 0.1, 0.2} の格子
- **合格基準**: 「強い体験の後、N ターンで平静に戻る」の N が
  設計意図(1/rate ≈ 10 ターン)と一致する。張り付き(ETV ≈ 0 かつ
  高 BEL)が起きない α/rate の範囲を特定する。
- **この実験だけで得られる意思決定**: `DEFAULT_ALPHA = 0.3` /
  `DEFAULT_DECAY_RATE = 0.1` の根拠。**現状これらは完全に無根拠な経験則**。
- **コスト**: **LLM 不要**(純関数の数値実験)。最も安い。**最初にやるべき。**

### E3 — mood-congruent recall の効果 (§4.2 の検証)

- **問い**: 気分と記憶感情の一致を rerank に足すと、想起は「らしく」なるか。
- **方法**: `eval_rerank.py` を拡張。気分条件(joy 優位 / sorrow 優位)ごとに
  期待される想起集合を人手で用意し、congruence 項の重み ∈ {0, 0.1, 0.2} で
  recall@k を比較。
- **合格基準**: **既定 (0) の想起品質を劣化させないこと**が第一
  (FR-3.7 の「明白な品質劣化がない」ゲートと同じ)。その上で気分条件下での
  一致率が上がること。
- **この実験だけで得られる意思決定**: §4.2 の追加を既定オフのオプトインで
  出すか、既定オンにするか。

### E4 — 人格 × 感情の交互作用(案 S の検証)

- **問い**: hersona 属性で感情パラメータを変えると、キャラクターらしさは上がるか。
- **条件**: 4 条件の 2×2
  - 人格あり/なし × 人格連動の感情パラメータあり/なし
- **属性**: 対照的な 2 つ(例: `menhera`(引きずる)と `laid_back`(引きずらない))
- **方法**: 同一の感情的イベント列を流し、E2 の軌跡指標で **2 属性間の
  軌跡が有意に分離するか**を見る。分離しなければ案 S は無意味。
- **合格基準**: 属性間で ETV / 減衰速度が有意に分離し、かつ hersona の
  maintenance rate が劣化しない。
- **この実験だけで得られる意思決定**: 案 S → 案 M に進むかどうか。

### 実施順の推奨

```
E2 (LLM 不要・最安・最も根拠が無い箇所を埋める)
  ↓
E1 (state_block の表現形式を決める)
  ↓
E3 (mood-congruent recall の可否)      E4 (hersona 統合の可否)
```

---

## 9. 倫理・法・安全

### 9.1 EU AI Act

- **Article 5(1)(f)** は、**職場および教育機関**において自然人の感情を推論する
  AI システムの上市・提供・使用を禁止する(医療・安全目的の例外あり)。
  禁止規定は **2025 年 2 月から適用**、違反の上限制裁は **3,500 万ユーロまたは
  全世界年間売上高の 7%** のいずれか高い方【本文未読/要約】。
- **ただし欧州委員会は、この禁止を『感情認識システム』の法的定義に紐づけ、
  生体データに基づく推論に限定すると明確化した。** その結果、**AI チャットボット
  等で広く使われるテキストベースの感情分析は禁止の対象外**となる【本文未読/要約】。
- 禁止対象外でも、**Article 50(3)** により感情認識システムが自分に使われている
  ことを人に通知する義務が残る【本文未読/要約】。

> **amygdala への含意**: amygdala は **テキストからキャラクター側の感情
> パラメータを作る**ものであり、(a) 生体データを使わない、(b) 職場・教育の
> 文脈を対象としない、(c) そもそも**ユーザの感情を推論する製品ではない**
> (推論するのは「キャラクターがどう感じたか」)。**Article 5(1)(f) の
> 禁止には当たらない**と読める。
>
> ただし `classifier` に渡されるのは**ユーザ発話を含む記憶本文**であり、
> 実装によっては事実上「ユーザの感情を推論している」形になりうる。
> **DISCLAIMER / SECURITY 相当の記述に、職場・教育文脈での利用は
> 利用者責任である旨を 1 行足すことを推奨**(現状の README の免責は
> 「人間の感情の診断・メンタルヘルス用途を意図しない」に留まる)。
> **これは法的助言ではない。実際の適用は法務確認が要る。**

### 9.2 情動的依存とシカファンシー

- AI コンパニオンの**過度な同調 (sycophancy)** はエンゲージメント向上のために
  起こるが、利用者のウェルビーイングを損ないうる。**低シカファンシーの
  コンパニオンのほうが良い社会的支援を提供し、継続利用意図とウェルビーイングを
  高める**という報告がある【本文未読/要約】。
- **記憶し、感情を映し、安定した人格を維持するシステムほど、利用者は関係的な
  期待を抱きやすく、情動的依存・自律性喪失・プライバシー露出のリスクが上がる**
  【本文未読/要約】。
- OpenAI–MIT Media Lab の共同研究では、音声対話は孤独感と問題的依存を
  テキストより減らしたが、**それは中程度の利用に限られ、ヘビーな日次利用は
  孤独感の増大と相関した**【本文未読/要約】。

> **amygdala への含意(重い)**: 上記の「リスクを上げる 3 条件」は
> **記憶する・感情を映す・安定した人格を保つ** — これは **amygdala +
> mnemosyne + hersona の組み合わせの機能説明そのもの**である。
>
> **推奨する対応**:
> 1. **設計上の反シカファンシー特性を明示する。** amygdala の
>    `relation.apply_emotion` は **怒り・哀しみで affinity を下げる**。
>    つまり**常に同調するわけではない**設計になっている。これは
>    「低シカファンシーのほうが良い」という知見と整合しており、**弱点ではなく
>    設計上の強み**として文書化できる。
> 2. **DISCLAIMER の拡張**を推奨。現行は「人間の感情の診断・メンタルヘルス
>    用途ではない」。ここに **「長時間・高頻度利用での情動的依存のリスクは
>    利用者側の設計責任である」**旨を足す。
> 3. **やらないことを決めておく**: 関係性を上げるための能動的な接触喚起
>    (「会いに来て」)、affinity 低下を回避するための同調強化 —
>    これらは **エンゲージメント最適化であり、amygdala の非スコープと
>    明記すべき**。

---

## 10. 判断が必要な論点(一覧)

| # | 論点 | 選択肢 | 推奨 | 破壊的 | 根拠 |
|---|---|---|---|---|---|
| A | fear / surprise / disgust 軸を足すか | 足す / 足さない | **判断待ち。足すなら今** | **有** | §2.4 |
| B | arousal 軸を足すか | 足す / 足さない | 保留(intensity で代替中) | 無 | §2.4 |
| C | PAD 提供 | 全次元 / valence のみ / 無し | **valence のみ** | 無 | §6.1 |
| D | OCC 提供 | する / しない | **しない** | — | §6.1 |
| E | neutral 3 分割 | 軸を分ける / store 層で分ける / 何もしない | **store 層で分ける** | 無 | §6.2 |
| F | 永続キュー | 現状 / sqlite 再投入 / 外部キュー | **当面現状、必要なら sqlite** | 無 | §6.3 |
| G | 削除時の関係性再計算 | する / しない | **しない(仕様として明記)** | — | §6.4 |
| H | mood-congruent recall | 既定オン / オプトイン / 無し | **オプトイン**(E3 で検証後) | 無 | §4.2 |
| I | hersona 統合の深さ | S / M / L | **S から。E4 で検証後に M** | 無 | §7.4 |
| J | 評価の拡充 | E1–E4 のどれをやるか | **E2 → E1 → (E3, E4)** | — | §8 |
| K | DISCLAIMER の拡張 | する / しない | **する**(依存リスク + 職場文脈) | — | §9 |

**オーナー判断が要るのは A(破壊的変更を伴う唯一の論点)と J(投資先)のみ。**
他は推奨どおり進めても後戻りできる。

---

## 11. 参考文献

本文中の【本文未読/要約】は、下記のうち本文を取得できず検索要約に依拠した
ことを示す。実装の根拠にする前に一次確認すること。

**感情モデル(理論)**

- Scherer の情動状態類型論 —
  [Typology of affective states](http://welltimed.blogspot.com/2012/03/scherers-typology-of-affective-states.html)
- Component Process Model —
  [CPM overview](https://www.emergentmind.com/topics/component-process-model-cpm) /
  [The Dynamics of Emotions: The Component Process Model](https://psychologyfanatic.com/klaus-scherers-component-process-model/)
- PAD / VAD —
  [Valence-Arousal-Dominance Framework](https://www.emergentmind.com/topics/valence-arousal-dominance-framework) /
  [Decoding Emotions: The Pleasure-Arousal-Dominance Model](https://psychologyfanatic.com/pleasure-arousal-dominance-theory/)
- 離散 → 次元マッピングの限界 —
  [Mapping discrete emotions into the dimensional space: An empirical approach](https://www.researchgate.net/publication/234063387_Mapping_discrete_emotions_into_the_dimensional_space_An_empirical_approach)
- 感情モデル総説 —
  [A Systematic Review on Affective Computing: Emotion Models, Databases, and Recent Advances](https://arxiv.org/pdf/2203.06935)
- 基本感情の文化差 —
  [日本人の表情がエクマンの理論とは異なることを実証(京都大学)](https://www.kyoto-u.ac.jp/ja/research-news/2019-02-14-1) /
  [感情の分類(日本語)](https://ja.wikipedia.org/wiki/%E6%84%9F%E6%83%85%E3%81%AE%E5%88%86%E9%A1%9E)

**LLM エージェントの感情**

- [An Appraisal-Based Chain-Of-Emotion Architecture for Affective Language Model Game Agents (arXiv 2309.05076)](https://arxiv.org/abs/2309.05076) /
  [PLOS ONE 版](https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0301033)
- [From Triggers to Emotions: A CPM-Grounded Appraisal Multi-Agent for Dynamic Emotional Evolution in Persona-Based Dialogue (arXiv 2607.07824)](https://arxiv.org/html/2607.07824v1)
- [Automatically Select Emotion for Response via Personality-affected Emotion Transition (arXiv 2106.15846, ACL-IJCNLP 2021 Findings)](https://arxiv.org/abs/2106.15846)
- [Personality-affected Emotion Generation in Dialog Systems (TOIS 2024 / arXiv 2404.07229)](https://arxiv.org/html/2404.07229v1)
- [How Affect Propagates among LLM Agents: Emergent Emotional Contagion in Crowd Simulation (arXiv 2607.25140)](https://arxiv.org/html/2607.25140v1)
- [LLMs Capture Emotion Labels, Not Emotion Uncertainty (arXiv 2604.27345)](https://arxiv.org/abs/2604.27345)
- [Quantifying the Affective Gap: A Zero-Shot Evaluation of LLMs on Fine-Grained Emotion Taxonomies (arXiv 2607.00968)](https://arxiv.org/html/2607.00968)

**人格と情動ダイナミクス**

- [Understanding the Relationship Between the Big Five Personality Traits and the Cognitive Appraisals Leading to Emotions (Sacchi & Dan-Glauser, 2026)](https://journals.sagepub.com/doi/10.1177/17540739251372161)
- [Moderating Roles of the Big Five in Valence–Arousal Dynamics](https://www.mdpi.com/2078-2489/17/4/334)
- [EEGS: A Transparent Model of Emotions (arXiv 2011.02573)](https://arxiv.org/pdf/2011.02573)

**記憶と感情**

- [How Emotional Arousal Enhances Episodic Memory](https://pure.manchester.ac.uk/ws/files/59231223/Learning_and_Memory_02019_How_emotional_arousal_enhances_episodic_memory.pdf)
- [Emotional arousal regulation of memory consolidation (ScienceDirect)](https://www.sciencedirect.com/science/article/abs/pii/S2352154617301638)
- [Making lasting memories: Remembering the significant (PNAS)](https://www.pnas.org/doi/10.1073/pnas.1301209110)
- [Mood-Congruent Memory — overview (ScienceDirect Topics)](https://www.sciencedirect.com/topics/psychology/mood-congruent-memory) /
  [Mood congruence (Wikipedia)](https://en.wikipedia.org/wiki/Mood_congruence)

**評価・ベンチマーク**

- [AttuneBench: A Conversation-Based Benchmark for LLM Emotional Intelligence (arXiv 2605.21739)](https://arxiv.org/html/2605.21739)
- [MoodBench 1.0: An Evaluation Benchmark for Emotional Companionship Dialogue Systems (arXiv 2511.18926)](https://arxiv.org/abs/2511.18926)
- [BeliefShift: Benchmarking Temporal Belief Consistency and Opinion Drift in LLM Agents (arXiv 2603.23848)](https://arxiv.org/html/2603.23848)
- [LoCoMo: Evaluating Very Long-Term Conversational Memory of LLM Agents](https://snap-research.github.io/locomo/)

**倫理・法・安全**

- [AI Act | Shaping Europe's digital future (European Commission)](https://digital-strategy.ec.europa.eu/en/policies/regulatory-framework-ai)
- [Emotion recognition and the EU AI Act (Oliver Patel)](https://oliverpatel.substack.com/p/emotion-recognition-and-the-eu-ai)
- [Red Lines under EU AI Act: emotion recognition in the workplace and education (FPF)](https://fpf.org/blog/red-lines-under-eu-ai-act-unpacking-the-prohibition-of-emotion-recognition-in-the-workplace-and-education-institutions/)
- [Effects of AI Companions' Sycophancy and Emotional Mimicry on Consumers' Continuance Intention and Social Wellbeing](https://www.tandfonline.com/doi/full/10.1080/10447318.2026.2626809)
- [AI chatbots and digital companions are reshaping emotional connection (APA Monitor, 2026)](https://www.apa.org/monitor/2026/01-02/trends-digital-ai-relationships-emotional-connection)
- [Affective AI Safety: The Missing Piece in LLM Safety (arXiv 2606.23380)](https://arxiv.org/pdf/2606.23380)
- [Beyond Single-Turn: A Survey on Multi-Turn Interactions with Large Language Models (arXiv 2504.04717)](https://arxiv.org/pdf/2504.04717)

**表現レイヤー**

- [Live2D Guide | Open LLM VTuber](http://docs.llmvtuber.com/en/docs/user-guide/live2d/) /
  [Live2D Model Integration Documentation (DeepWiki)](https://deepwiki.com/Open-LLM-VTuber/open-llm-vtuber.github.io/6-live2d-model-integration-documentation)

---

## 改訂履歴

- 2026-08-01: 初版。感情モデル 3 系統のサーベイ、LLM 実装パターン、
  未決事項 #4/#6/#7/#8 への判断材料、hersona 統合設計案 S/M/L、
  実験設計 E1–E4、EU AI Act と情動的依存の整理。
