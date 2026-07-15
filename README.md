# SNS Buzz Research Lab

株式会社ミツワ向けの、証拠に基づくSNSトレンド・バズ研究システムです。

> **重要**: このシステムは会社PCへPython等をインストールして使うものでは
> ありません。「ブラウザ → Claude Code → GitHubリポジトリ」だけで使える
> ように設計されています。詳しくは下記「クラウド実行の考え方」を参照してください。

---

## 1. このシステムは何か

全国・海外のSNSで実際に伸びている投稿を集め、

- 何が伸びているか（観測）
- なぜ伸びたか（分析）
- 他業界の「バズ構造」を自動車業界へどう転用できるか（転用）
- 株式会社ミツワなら何を投稿すべきか（企画）
- 実際に投稿した結果はどうだったか（振り返り）

を毎週積み重ねていく研究システムです。「AIに毎週ネタを10個出してもらう
だけのツール」ではなく、観測→分析→転用→実行→学習の循環を継続することを
目的としています。

## 2. できること

- 手動で見つけた投稿URLを登録して、永続データとして蓄積する
- 自社投稿の実績数値（リーチ・保存・問い合わせ件数など）を蓄積する
- 同一アカウント内の「通常投稿と比べて何倍伸びたか」を自動計算する
- 週次レポート（Markdown）を自動生成する
- SQLiteが消えても、GitHub上のデータから完全に復元できる

## 3. できないこと（正直な現状）

- Instagram / X / YouTube / TikTokからの自動収集（現時点では未接続。
  `config/sources.yaml` で `NOT_IMPLEMENTED` と明記しています）
- Claude APIによる分析の完全自動化（分析プロンプトは `prompts/` に
  用意していますが、実行は人間またはClaude Codeとの対話で行います）
- 完全自動の定期実行（GitHub Actions等。将来的な拡張として設計はして
  ありますが、現時点では手動実行が前提です）

できないことを「できたことにする」実装はしていません。

## 4. クラウド実行の考え方

このプロジェクトのPythonコード・SQLite・テスト・レポート生成は、
すべて **Claude Codeのクラウド実行環境** の中で動かします。

```text
会社PC（ブラウザだけ）
   ↓
Claude Codeを開く
   ↓
GitHub上のこのPrivate Repositoryを開く
   ↓
Claude Codeへ「◯◯してください」と日本語で依頼する
   ↓
生成された reports/ 配下のレポートを読む
```

会社PCに Python・Node.js・SQLite・Git 等をインストールする必要はありません。

## 5. データの持ち方（最重要）

**`data/runtime/sns_buzz.sqlite` は正本ではありません。** いつ消えても、
`data/store/*.jsonl`（GitHubで管理されているテキストファイル）から
完全に再構築できます。

```text
data/store/*.jsonl  … 正本（Gitで管理）
      ↓ python scripts/rebuild_runtime_db.py
data/runtime/sns_buzz.sqlite  … 分析用DB（Git管理外、いつでも作り直せる）
```

## 6. フォルダ説明

```text
CLAUDE.md          … AIエージェント向けのルールブック（必読）
config/            … プロジェクト設定・情報源・キーワード・スコア設定
inbox/             … 人間が手動でデータを投入する場所（URL・自社投稿数値）
data/store/        … 永続データの正本（JSONL）
data/raw/          … 収集した生データ（日付ごと、変更しない）
data/runtime/      … 再構築可能なSQLite（Git管理外）
data/exports/      … CSV出力
db/schema.sql       … SQLiteのテーブル定義
scripts/           … 実行可能なPythonスクリプト群
src/sns_buzz_lab/  … 共通ライブラリ（スコアリング・検証・DB再構築など）
prompts/           … バズ分析・企画生成用のAIプロンプト
reports/           … 週次レポート（Markdown、Gitで管理）
state/             … 実行状態の記録
tests/             … テストコード
```

## 7. Claude Codeでの初回セットアップ

新しいクラウド環境（または新しい会話）を開いたら、まず以下をClaude Codeへ
依頼してください。

> 「`python scripts/bootstrap.py` を実行してください」

これだけで、必要なフォルダ・ファイルの確認、設定の検証、SQLiteの
再構築までが完了します。

## 8. 手動URL追加方法

伸びている投稿を見つけたら、`inbox/manual_urls.csv` に1行追加してください
（列: `url, platform, added_at, added_by, note, status`）。`status` 列は
空欄のままでOKです。追加後、Claude Codeへ次のように依頼します。

> 「`python scripts/import_manual_urls.py` を実行してください」

取り込みが終わると、その行の `status` が `imported`（または
`duplicate`）に自動更新されます。

## 9. 自社投稿数値の追加方法

自社でSNS投稿をしたら、`inbox/own_post_metrics.csv` に実績数値を追加し、
Claude Codeへ次のように依頼します。

> 「`python scripts/import_own_metrics.py` を実行してください」

同じURLでも `captured_at`（取得日時）が異なれば、新しい記録として
追加されます（過去の数値は上書きされません）。

## 10. 週次処理をClaude Codeへ依頼する方法

> 「週次パイプラインを実行してください」

と伝えるだけで、Claude Codeが `python scripts/run_weekly_pipeline.py` を
実行します。内容を確認したいだけの場合は

> 「週次パイプラインをdry-runで実行してください」

と伝えれば、データを書き換えずに動作確認だけ行います
（`python scripts/run_weekly_pipeline.py --dry-run`）。

その後、`prompts/WEEKLY_MASTER.md` に沿ってバズ解剖・パターン分析・
企画生成をClaude Codeと一緒に進めることで、レポートの内容がより
充実していきます。

## 11. レポート確認場所

`reports/YYYY-WXX/`（例: `reports/2026-W29/`）に、以下のファイルが
生成されます。

```text
00_run_status.md         … 実行結果サマリー
01_executive_summary.md  … 5分で読める週次サマリー
02_top_posts.md          … 注目投稿の詳細
03_buzz_patterns.md      … バズ構造の一覧
04_idea_cards.md         … 企画案
05_own_account_review.md … 自社アカウント振り返り
appendix_candidates.csv  … 候補投稿の全リスト
```

## 12. 設定変更方法

`config/*.yaml` を直接編集してください（YAML形式のテキストファイルです）。
主な設定：

- `project.yaml` … 週次の目標件数など
- `sources.yaml` … 情報源ごとの有効/無効
- `scoring.yaml` … バズ判定の倍率しきい値・スコアの重み
- `watch_accounts.yaml` … 固定観測アカウント（実在確認済みのみ登録）
- `keywords_ja.yaml` / `keywords_en.yaml` … 検索キーワード辞書

## 13. 秘密情報の管理

`.env.example` をコピーして `.env` を作成し、必要な値だけ設定してください。
`.env` はGitへコミットされません（`.gitignore`で除外済み）。現時点では
どのAPIキーも未使用（未接続）です。

## 14. トラブル時の確認場所

| 症状 | 確認方法 |
|---|---|
| データがおかしい | `python scripts/validate_data.py` を実行 |
| SQLiteの中身が古い/おかしい | `python scripts/rebuild_runtime_db.py` を再実行 |
| 直近の実行結果を知りたい | `state/last_run.json` と `data/store/runs.jsonl` を確認 |
| 再観測が必要な投稿を知りたい | `state/pending_followups.json` を確認 |
| テストが通るか確認したい | `pytest` を実行（`requirements.txt` の依存が必要） |

## 15. 開発ルール

AIエージェント（Claude Code含む）がこのリポジトリを編集する際の
ルールは [CLAUDE.md](CLAUDE.md) にまとめています。特に「観測事実と
AI分析を混同しない」「SQLiteを唯一の正本にしない」の2点は最重要です。
