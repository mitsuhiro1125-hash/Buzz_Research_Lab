# CLAUDE.md

このファイルはClaude Code（および他のAIエージェント）がこのリポジトリで作業する際のルールブックである。

## Project purpose

このリポジトリ（SNS Buzz Research Lab）は、証拠に基づくSNSトレンド・バズ研究システムである。

目的は次のとおり：

- 全国・海外SNSで高パフォーマンスな投稿を発見する
- なぜ伸びたかを構造レベルで分析する
- 再利用可能な「バズ構造（パターン）」を会社の知識として蓄積する
- 他業界のバズ構造を自動車業界へ転用する
- 株式会社ミツワ向けのSNS企画案を生成する
- 自社投稿の実績を記録し、次回分析へ反映する

単発でSNSネタを生成するツールではなく、観測→分析→転用→実行→学習の循環を継続する研究システムとして扱うこと。

## Runtime environment

このプロジェクトは **Claude Codeのクラウド実行環境** を前提とする。

- ユーザーの会社PCへ Python / Node.js / SQLite / Git / その他開発環境をインストールすることを前提にしてはいけない。
- README・手順書に「まず会社PCに◯◯をインストールしてください」という手順を書かない。
- 実際のPython実行・データ加工・SQLite生成・スコア計算・テスト・レポート生成は、すべてClaude Codeのクラウド実行環境（または将来のCI環境）で行う。
- ユーザーの操作は基本的に「ブラウザ → Claude Code → GitHub Private Repository → 生成されたレポート閲覧」で完結する。

## Data persistence（最重要）

**SQLiteを唯一の正本にしてはいけない。**

- 永続データの正本は `data/store/*.jsonl` である。
- `data/runtime/sns_buzz.sqlite` は永続JSONLから実行時に再構築される分析用DBであり、Git管理しない（`.gitignore`参照）。
- SQLiteが消失しても `scripts/rebuild_runtime_db.py` を実行すれば `data/store/*.jsonl` から同じ内容に再構築できる状態を常に維持すること。
- SQLite再構築処理は `data/store/` の内容を変更してはならない（読み取り専用として扱う）。
- 週次レポート（Markdown）は `reports/YYYY-WXX/` へ保存し、Gitで管理する。

### データの3層構造

1. **永続データ**（正本）: JSONL / CSV / YAML / Markdown（`data/store/`, `inbox/`, `config/`, `reports/`）
2. **分析用データベース**（再構築可能）: SQLite（`data/runtime/`）
3. **人間向け成果物**: Markdown / CSV（`reports/`, `data/exports/`）

## Core rules（必須ルール）

1. 投稿・URL・数値・日付・フォロワー数を捏造しない。
2. 不明データは `null`（取得不能）として扱い、推測値で埋めない。
3. 観測事実（`metric_snapshots`等）とAI分析（`post_analyses`等）を明確に分離する。
4. 過去の metric snapshot を上書きしない。新しい観測は常に新しいsnapshotとして追加する。
5. ログイン回避・CAPTCHA回避・アクセス制限回避を行わない。
6. 可能な場合は公式APIまたは許可された情報源を優先する。
7. 異なるSNSの生の数値（views/impressions/reach等）を同じ意味として単純比較しない。
8. 「自社に合わない」という理由だけで探索段階の投稿・パターンを除外しない。
9. 1投稿だけで普遍的なバズ構造と断定しない（`evidence_count`が低い場合は `UNCERTAIN` とする）。
10. 分析結果から可能な限り元投稿（URL）へ追跡できる状態を維持する。
11. 同じ投稿を重複登録しない（`platform + external_post_id` → `canonical_url` → 正規化URL の優先順位で判定）。
12. AI推論値を実測値カラムへ保存しない（`post_analyses`等の別テーブル・別カラムに保存する）。
13. SQLiteが消失しても永続データ（JSONL）から再構築できる状態を維持する。
14. 外部連携が失敗しても既存の永続データを破壊しない（部分失敗時は`PARTIAL`扱いとし、書き込み前の検証を徹底する）。

## 実装できていないもの（正直に扱うこと）

以下は現時点で実装しない。「できたことにする」ことを禁止する。

- 権限のないInstagramデータの自動取得
- 規約上問題のあるスクレイピング、認証回避、非公開データ取得
- X API / YouTube Data API / TikTok APIとの実接続（設定の枠のみ用意）
- Claude APIによる自動分析（プロンプトのみ用意、実行は人間 or Claude Codeが手動で行う）
- GitHub Actions等による完全自動の定期実行（手動実行 → Claude Code Routineへの拡張を想定した設計のみ）

未実装の情報源は `config/sources.yaml` で `enabled: false` および `collection_method: manual|disabled|not_implemented` として明示する。

## セキュリティ

- APIキー・パスワード・トークンをコードへ直書きしない。
- 秘密情報をログへ出力しない。
- `.env` はGit管理しない。
- 顧客氏名・電話番号・住所・車両所有者情報などの個人情報はこのシステムに保存しない。自社投稿の集計データ（リーチ・保存数・問い合わせ件数等）のみを扱う。

## 開発時の参照

- ディレクトリ構成・データモデルの詳細は [README.md](README.md) を参照。
- スコアリングのロジックは `src/sns_buzz_lab/scoring.py` と `config/scoring.yaml` を参照。
- テストは `tests/` 配下。変更時は関連テストを更新すること。
