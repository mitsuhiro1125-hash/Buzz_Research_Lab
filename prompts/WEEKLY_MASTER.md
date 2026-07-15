# WEEKLY_MASTER — 週次処理の統括プロンプト

このプロンプトは、ユーザーが Claude Code へ「週次パイプラインを実行してください」
と依頼したときに、Claude Code が全体を統括するための手順書。

機械的な部分（データ収集・正規化・重複排除・スコア計算・レポート雛形生成）は
`scripts/run_weekly_pipeline.py` が実行する。人間の判断力が必要な部分
（バズ解剖・パターン判定・企画生成）は、このプロンプトに沿って
Claude（AI）が `prompts/POST_ANALYSIS.md` 等を使って行う。

## 全体フロー

```text
候補確認
  ↓ python scripts/run_weekly_pipeline.py で自動収集・スコアリングまで実行
データ品質確認
  ↓ python scripts/validate_data.py の結果を確認
スコアリング済み候補の確認
  ↓ data/exports/research_candidates_*.csv
研究対象30件選定
  ↓ config/project.yaml research.deep_analysis_target 件（デフォルト30）
バズ解剖
  ↓ prompts/POST_ANALYSIS.md に沿って、選定した各投稿を分析し
    post_analyses.jsonl へ追記
パターン分析
  ↓ prompts/PATTERN_ANALYSIS.md に沿って、既存/新規パターンを判定し
    patterns.jsonl / pattern_links.jsonl を更新
今週の変化抽出
  ↓ 先週のpatterns.jsonlと比較し、新規・昇格・降格を確認
自動車転用 → 企画20案
  ↓ prompts/IDEA_GENERATION.md に沿って広く20件のideasを生成
詳細企画10案
  ↓ 20件の中から実行可能性の高い10件を詳細化
自社投稿振り返り
  ↓ own_posts.jsonl / own_post_snapshots.jsonl があれば分析
週次レポート生成
  ↓ python scripts/generate_weekly_report.py
```

## 実行手順（Claude Codeへの依頼例）

1. ユーザーが `inbox/manual_urls.csv` へ候補URLを追加する（任意）。
2. ユーザーが Claude Code へ「週次パイプラインを実行してください」と依頼。
3. Claude Codeは `python scripts/run_weekly_pipeline.py` を実行する。
4. 実行結果（`reports/YYYY-WXX/00_run_status.md`）を確認する。
5. `data/exports/research_candidates_*.csv` の上位から、
   `prompts/POST_ANALYSIS.md` に沿って重要投稿を分析し、
   `post_analyses.jsonl` へ追記する。
6. 新しい分析結果をもとに `prompts/PATTERN_ANALYSIS.md` で
   パターンを更新する。
7. `prompts/IDEA_GENERATION.md` で企画案を生成し `ideas.jsonl` へ追記する。
8. `python scripts/rebuild_runtime_db.py` を再実行し、
   `python scripts/generate_weekly_report.py` でレポートを再生成する
   （分析・企画データを反映した最終版として）。

## 遵守事項

CLAUDE.md の Core rules を必ず守ること。特に、AI分析（`post_analyses`,
`ideas` 等）と観測事実（`metric_snapshots`）を絶対に混同しないこと。
