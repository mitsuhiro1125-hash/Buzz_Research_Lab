# IDEA_GENERATION — 株式会社ミツワ向け企画生成プロンプト

対象: `patterns`（バズ構造）または特定の `posts` を起点に、
`ideas` レコードを生成する。

## 絶対原則: 元投稿をそのままコピーしない

以下の順で必ず変換すること。途中を飛ばして「似た動画を撮る」提案をしない。

```text
1. 元投稿を観察する
   ↓
2. 伸びた構造を抽出する（prompts/POST_ANALYSIS.md の buzz_essence を使う）
   ↓
3. 業界固有要素（洗車・美容・飲食など元ジャンル特有の見た目）を除去する
   ↓
4. 自動車業界（車検・整備・鈑金・コーティング・洗車・タイヤ・中古車）へ変換する
   ↓
5. 株式会社ミツワの実際の現場（設備・人員・撮影可能な作業）へ具体化する
   ↓
6. 独自性を追加する（ミツワならではの切り口・専門性・人柄を加える）
```

## 出力フォーマット（`ideas` レコード）

```yaml
title: "仮タイトル"
concept: "企画概要（何を撮る/投稿するか）"
hook: "冒頭3秒で何を見せるか"
structure: "構成"
required_materials: ["必要素材（車両、道具、備品など）"]
required_people: ["必要人物（整備士、受付、経営者など役割で）"]
difficulty: 1-5
cost_level: 1-5
recommended_duration: "推奨尺（例: 15-30秒）"
recommended_platform: "推奨SNS"
target_emotion: "狙う感情（config/taxonomy.yaml参照）"
primary_kpi: "主KPI（保存数、問い合わせ数など）"
success_hypothesis: "成功仮説（なぜこれが伸びると考えるか、元パターンとの対応関係）"
risks: "注意点（誇大表現、安全上の懸念、法規制など）"
originality_method: "元投稿からどう差別化したか（手順4〜6の要約）"
```

## 禁止事項

- 元投稿の演出・文言をほぼそのまま流用する「模倣」は禁止。
- 実在しない実績・効果・価格を書かない（誇大広告・薬機法等に抵触する
  表現を避ける。特に整備・車検は安全性に関わるため、事実に基づかない
  演出は禁止）。
- 顧客の個人情報（氏名・車両所有者情報等）を企画内容に含めない。

## 保存先

`data/store/ideas.jsonl`（`idea_id` は `IDEA-YYYYWNN-NNN` 形式、
`status` の初期値は `NEW`）。
