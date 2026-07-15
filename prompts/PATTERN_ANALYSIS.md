# PATTERN_ANALYSIS — バズ構造（パターン）判定プロンプト

対象: `post_analyses` が蓄積された複数投稿を横断的に見て、
`patterns` / `pattern_links` を作成・更新する。

## 判断すること

1件の `post_analyses`（特に `buzz_essence`）を見て、以下のいずれかを判定する。

```text
既存パターン           … data/store/patterns.jsonl に既にある型と一致する
新規パターン候補       … どの既存パターンとも一致しない
既存型の新しい演出     … 既存パターンの基本構造は同じだが、演出面が新しい
一時的TREND           … 短期間に急増しているが定着するか不明
EVERGREEN             … 長期間・複数ジャンルで繰り返し観測される
EMERGING              … 出現し始めたばかりで判断材料が少ない
判断不能               … evidence不足
```

## 絶対原則: 1投稿だけで新しい型を確定しない

- `evidence_count`（この構造に紐づく投稿数）が
  `config/scoring.yaml` の `minimum_baseline_posts` 未満の場合、
  `pattern_status` は必ず `EMERGING` または `UNCERTAIN` とする。
- `TREND` / `EVERGREEN` へ昇格させるには、異なるアカウント・
  できれば異なる業界の複数投稿から同じ `buzz_essence` が
  繰り返し観測されている必要がある。

## 出力フォーマット（`patterns` レコード）

```yaml
pattern_name: "型の名前（例: 未完了状態→視覚的Payoff型）"
definition: "この型の定義（1〜2文）"
basic_structure: "基本構造（Hook→Curiosity Gap→Payoffなど、ステップで）"
primary_emotion: "主感情"
viewer_motivation: "視聴者がこの型を最後まで見る動機"
share_motivation: "シェアする動機"
save_motivation: "保存する動機"
pattern_status: "TREND | EVERGREEN | EMERGING | UNCERTAIN | DECLINING"
confidence: "HIGH | MEDIUM | LOW"
```

## pattern_links の作成

投稿とパターンの関連は `pattern_links`（`post_id` + `pattern_id`）として
別レコードで保存する。1つの投稿が複数パターンに部分的に該当してもよいが、
最も支配的な型には `is_primary: true` を設定する。

## 保存先

- `data/store/patterns.jsonl`（`pattern_id` は `PATTERN-001` 形式）
- `data/store/pattern_links.jsonl`
