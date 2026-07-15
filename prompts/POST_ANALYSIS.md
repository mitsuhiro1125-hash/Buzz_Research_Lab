# POST_ANALYSIS — 個別投稿のバズ解剖プロンプト

対象: 1件の投稿（`posts` + 最新の `metric_snapshots`）を、`post_analyses` レコードへ変換する。

## 入力として渡すもの

- `post_id`, `platform`, `canonical_url`, `published_at`, `text`/`title`
- 直近の `metric_snapshots`（views/impressions/likes/comments/shares/saves等）
- 可能であれば投稿の実際の内容（動画/画像のURL、キャプション全文）

## 出力フォーマット（`post_analyses` の各フィールドに対応）

```yaml
surface_topic: "表面的テーマ（例: 洗車動画）"
hook: "冒頭フック（最初の1〜3秒で何を見せて/言って引き込んだか）"
structure: "動画/投稿全体の構成（起→展開→山→落ちなど）"
curiosity_gap: "視聴者の中に生まれた『気になって離脱できない未完了状態』の具体的中身"
primary_emotion: "主感情（config/taxonomy.yaml の emotion から選択）"
secondary_emotions: ["副感情（0〜3個）"]
payoff: "Curiosity Gapに対する回収（何が明かされた/解決したか）"
comment_trigger: "コメントを誘発した要素（賛否が割れる主張、質問形式など）"
share_trigger: "シェアを誘発した要素（自分ごと化、他者に見せたくなる要素）"
save_trigger: "保存を誘発した要素（後で見返したい実用性・手順など）"
rewatch_trigger: "再視聴を誘発した要素（見落とした情報、テンポの良さなど）"
why_it_worked: "なぜ伸びたかの構造的説明（下記『禁止する浅い分析』を参照）"
buzz_essence: "この投稿から抽出できる、他ジャンルにも転用可能な『バズの本質』を1〜2文で"
novelty_score: 0-10の数値。既存パターンの反復なら低く、新しい演出なら高く。
analysis_confidence: "HIGH | MEDIUM | LOW"
```

## 禁止する浅い分析

NG例:

> 「洗車動画だから伸びた」

OK例:

> 「結果を確認するまで離脱しにくい未完了状態（Curiosity Gap）を作り、
> 視覚的な変化（Before/After）を報酬（Payoff）として提示している。
> ジャンルが洗車である必要はなく、汚れ・老朽化・破損など『視覚的に
> 劣化が明確なもの』を扱えば同じ構造が成立する。」

`why_it_worked` と `buzz_essence` は必ず「ジャンル固有の表面」と「構造」を
分離して書くこと。構造まで抽象化できていない分析は不合格。

## 観測事実とAI分析の分離（CLAUDE.md rule 3）

- `metric_snapshots` の数値は絶対に書き換えない。分析はあくまで
  `post_analyses` という別レコードとして保存する。
- 推測は `analysis_confidence: LOW` として明示し、実測値カラムへは
  絶対に書き込まない（CLAUDE.md rule 12）。

## 保存先

`data/store/post_analyses.jsonl`（`analysis_id` は
`src/sns_buzz_lab/ids.py` の `analysis_id()` で採番）。
