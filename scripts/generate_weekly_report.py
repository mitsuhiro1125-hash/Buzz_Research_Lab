#!/usr/bin/env python3
"""Generates the weekly Markdown report set under reports/YYYY-WXX/.

    python scripts/generate_weekly_report.py [--run-id RUN-...] [--limit 30]

Produces:
    00_run_status.md
    01_executive_summary.md
    02_top_posts.md
    03_buzz_patterns.md
    04_idea_cards.md
    05_own_account_review.md
    appendix_candidates.csv

Every section is built strictly from data/store/*.jsonl and the
regenerated data/runtime/sns_buzz.sqlite. Where a section has no data
(e.g. no own-account posts yet), it says so explicitly rather than
fabricating an analysis (CLAUDE.md rule 1 / spec section 38).
"""
from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sns_buzz_lab import config, database, validation  # noqa: E402
from sns_buzz_lab.jsonl_store import read_records  # noqa: E402
from sns_buzz_lab.reporting import (  # noqa: E402
    format_multiplier, format_number, format_score, md_table, report_week_dir, write_report,
)
from sns_buzz_lab.scoring import median  # noqa: E402
from sns_buzz_lab.utils import iso_year_week, now_iso  # noqa: E402


def load_run(conn_runs: list[dict], run_id: str | None) -> dict | None:
    if run_id:
        for r in conn_runs:
            if r.get("run_id") == run_id:
                return r
        return None
    weekly = [r for r in conn_runs if r.get("run_type") == "WEEKLY"]
    pool = weekly or conn_runs
    if not pool:
        return None
    return sorted(pool, key=lambda r: r.get("started_at") or "", reverse=True)[0]


def fetch_top_candidates(conn, limit: int) -> list[dict]:
    rows = conn.execute(
        """
        SELECT p.*, rs.research_priority_score, rs.outlier_multiplier, rs.buzz_label,
               rs.velocity_bucket, rs.target_value, rs.metric_field, rs.sufficient_baseline,
               rs.snapshot_id
        FROM research_scores rs
        JOIN posts p ON p.post_id = rs.post_id
        ORDER BY rs.research_priority_score DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [dict(r) for r in rows]


def fetch_snapshot(conn, snapshot_id: str | None) -> dict | None:
    if not snapshot_id:
        return None
    row = conn.execute("SELECT * FROM metric_snapshots WHERE snapshot_id = ?", (snapshot_id,)).fetchone()
    return dict(row) if row else None


def fetch_analysis(conn, post_id: str) -> dict | None:
    row = conn.execute(
        "SELECT * FROM post_analyses WHERE post_id = ? ORDER BY analysis_version DESC LIMIT 1", (post_id,)
    ).fetchone()
    return dict(row) if row else None


def fetch_pattern_links(conn, post_id: str) -> list[dict]:
    rows = conn.execute(
        """
        SELECT pl.*, pt.pattern_name, pt.pattern_status FROM pattern_links pl
        JOIN patterns pt ON pt.pattern_id = pl.pattern_id
        WHERE pl.post_id = ?
        """,
        (post_id,),
    ).fetchall()
    return [dict(r) for r in rows]


def build_00_run_status(run: dict | None, posts: list[dict], issues) -> str:
    warnings = [i for i in issues if i.level == "WARNING"]
    errors = [i for i in issues if i.level == "ERROR"]
    by_platform: dict[str, int] = {}
    for p in posts:
        key = p.get("platform") or "unknown"
        by_platform[key] = by_platform.get(key, 0) + 1

    lines = ["# 00. Run Status", ""]
    if run:
        lines += [
            f"- Run ID: `{run.get('run_id')}`",
            f"- 実行種別: {run.get('run_type')}",
            f"- 開始: {run.get('started_at')}",
            f"- 完了: {run.get('completed_at')}",
            f"- 結果: {run.get('status')}",
            f"- 収集件数: {format_number(run.get('candidates_found'))}",
            f"- 深掘り件数: {format_number(run.get('candidates_analyzed'))}",
            f"- エラー件数: {format_number(run.get('error_count'))}",
        ]
    else:
        lines.append("- Run情報なし（run_id未指定、または runs.jsonl に該当レコードなし）")

    lines += ["", "## SNS別件数（累計・data/store/posts.jsonl全体）", ""]
    lines.append(md_table(["platform", "件数"], [[k, v] for k, v in sorted(by_platform.items())]))

    lines += ["", "## データ品質上の注意", ""]
    lines.append(f"- ERROR: {len(errors)}件 / WARNING: {len(warnings)}件（詳細は `python scripts/validate_data.py` 参照）")
    for issue in warnings[:10]:
        lines.append(f"  - {issue.format()}")

    return "\n".join(lines) + "\n"


def build_01_executive_summary(
    posts: list[dict], candidates: list[dict], patterns: list[dict], ideas: list[dict],
    own_posts: list[dict], own_snapshots: list[dict],
) -> str:
    lines = ["# 01. Executive Summary", ""]
    lines.append("## 1. 今週の結論")
    if candidates:
        lines.append(f"今週は{len(posts)}件の投稿を観測し、うち{len(candidates)}件をResearch Priority Scoreで深掘り対象として選定した。")
    else:
        lines.append("今週はスコアリング可能な投稿データがない（比較対象不足、または投稿データ未収集）。")

    lines += ["", "## 2. 最重要発見TOP3〜5", ""]
    if candidates:
        for c in candidates[:5]:
            lines.append(f"- `{c['post_id']}` ({c.get('platform')}) score={format_score(c.get('research_priority_score'))} — {c.get('canonical_url')}")
    else:
        lines.append("- データなし")

    lines += ["", "## 3. 今週の数字", ""]
    lines.append(md_table(
        ["指標", "値"],
        [
            ["観測投稿数（累計）", format_number(len(posts))],
            ["深掘り対象数", format_number(len(candidates))],
            ["バズ構造（累計）", format_number(len(patterns))],
            ["企画案（累計）", format_number(len(ideas))],
        ],
    ))

    lines += ["", "## 4. 注目投稿TOP10", ""]
    if candidates:
        rows = [
            [c["post_id"], c.get("platform"), format_score(c.get("research_priority_score")),
             format_multiplier(c.get("outlier_multiplier")), c.get("canonical_url")]
            for c in candidates[:10]
        ]
        lines.append(md_table(["post_id", "platform", "score", "通常比", "url"], rows))
    else:
        lines.append("データなし")

    lines += ["", "## 5. 注目バズ構造", ""]
    notable = sorted(patterns, key=lambda p: p.get("evidence_count") or 0, reverse=True)[:5]
    if notable:
        for p in notable:
            lines.append(f"- `{p['pattern_id']}` {p.get('pattern_name')} [{p.get('pattern_status')}] evidence={p.get('evidence_count')}")
    else:
        lines.append("- データなし（パターン未登録）")

    lines += ["", "## 6. 今週試す価値が高い企画TOP5", ""]
    top_ideas = [i for i in ideas if i.get("status") in (None, "NEW", "REVIEWING")][:5]
    if top_ideas:
        for i in top_ideas:
            lines.append(f"- `{i['idea_id']}` {i.get('title')}")
    else:
        lines.append("- データなし（企画未登録）")

    lines += ["", "## 7. 自社アカウントから分かったこと", ""]
    if own_posts and own_snapshots:
        lines.append("詳細は 05_own_account_review.md を参照。")
    else:
        lines.append("今週は分析可能な自社投稿データなし。")

    lines += ["", "## 8. 来週確認すること", ""]
    lines.append("- state/pending_followups.json の再観測対象を確認する（`python scripts/snapshot_metrics.py`）。")
    lines.append("- inbox/manual_urls.csv へ新規候補URLを追加する。")

    lines += ["", "## 9. データ上の注意", ""]
    lines.append("- 異なるSNSの生数値は単純比較していない（プラットフォームごとの主要指標を使用）。")
    lines.append("- outlier_multiplierは同一アカウントの比較対象投稿が最低5件ある場合のみ算出。")

    return "\n".join(lines) + "\n"


def build_02_top_posts(conn, candidates: list[dict]) -> str:
    lines = ["# 02. Top Posts", ""]
    if not candidates:
        lines.append("データなし。")
        return "\n".join(lines) + "\n"

    for c in candidates:
        snapshot = fetch_snapshot(conn, c.get("snapshot_id"))
        analysis = fetch_analysis(conn, c["post_id"])
        links = fetch_pattern_links(conn, c["post_id"])

        lines += [f"## {c['post_id']} — {c.get('platform')}", ""]
        lines.append(f"- 元URL: {c.get('canonical_url')}")
        lines.append(f"- 投稿日時: {c.get('published_at') or 'データなし'}")
        lines += ["", "### 観測事実（実測値）", ""]
        if snapshot:
            lines.append(md_table(
                ["指標", "値"],
                [
                    ["views", format_number(snapshot.get("views"))],
                    ["impressions", format_number(snapshot.get("impressions"))],
                    ["likes", format_number(snapshot.get("likes"))],
                    ["comments", format_number(snapshot.get("comments"))],
                    ["shares", format_number(snapshot.get("shares"))],
                    ["saves", format_number(snapshot.get("saves"))],
                    ["データ信頼度", snapshot.get("confidence") or "データなし"],
                ],
            ))
        else:
            lines.append("観測データなし")

        lines += ["", "### スコア", ""]
        lines.append(md_table(
            ["項目", "値"],
            [
                ["通常投稿比 (outlier multiplier)", format_multiplier(c.get("outlier_multiplier"))],
                ["伸長速度バケット", c.get("velocity_bucket") or "データなし"],
                ["Research Priority Score", format_score(c.get("research_priority_score"))],
                ["比較対象十分か", "はい" if c.get("sufficient_baseline") else "いいえ（データ不足）"],
            ],
        ))

        lines += ["", "### バズ解剖（AI分析。分析確信度に注意）", ""]
        if analysis:
            lines.append(f"- 分析確信度: {analysis.get('analysis_confidence') or 'データなし'}")
            lines.append(f"- なぜ伸びたか: {analysis.get('why_it_worked') or 'データなし'}")
            lines.append(f"- バズの本質: {analysis.get('buzz_essence') or 'データなし'}")
        else:
            lines.append("分析未実施（prompts/POST_ANALYSIS.md に沿って人間 or Claude が分析すること）")

        lines += ["", "### 関連バズ構造", ""]
        if links:
            for link in links:
                lines.append(f"- `{link['pattern_id']}` {link.get('pattern_name')} (relevance={link.get('relevance_score')})")
        else:
            lines.append("なし")
        lines.append("")

    return "\n".join(lines) + "\n"


def build_03_buzz_patterns(patterns: list[dict]) -> str:
    lines = ["# 03. Buzz Patterns", ""]
    by_status: dict[str, list[dict]] = {}
    for p in patterns:
        by_status.setdefault(p.get("pattern_status") or "UNCERTAIN", []).append(p)

    for status in ["EMERGING", "TREND", "EVERGREEN", "UNCERTAIN", "DECLINING"]:
        group = by_status.get(status, [])
        lines += [f"## {status}", ""]
        if group:
            rows = [[p["pattern_id"], p.get("pattern_name"), format_number(p.get("evidence_count")), p.get("confidence")] for p in group]
            lines.append(md_table(["pattern_id", "名称", "根拠件数", "確信度"], rows))
        else:
            lines.append("データなし")
        lines.append("")

    lines.append("## 次週継続監視")
    lines.append("- evidence_countが少ないUNCERTAIN/EMERGINGパターンは、追加事例が出るまで断定しない。")
    return "\n".join(lines) + "\n"


def build_04_idea_cards(ideas: list[dict], detail_limit: int) -> str:
    lines = ["# 04. Idea Cards", "", "## 簡易一覧", ""]
    if ideas:
        rows = [[i["idea_id"], i.get("title"), i.get("status"), i.get("recommended_platform")] for i in ideas]
        lines.append(md_table(["idea_id", "タイトル", "ステータス", "推奨SNS"], rows))
    else:
        lines.append("データなし")

    lines += ["", "## 詳細企画カード", ""]
    detail = ideas[:detail_limit]
    if not detail:
        lines.append("データなし")
    for i in detail:
        lines += [
            f"### {i['idea_id']} — {i.get('title')}", "",
            f"- 元投稿URL: {i.get('source_post_id') or 'データなし'}",
            f"- 元バズ構造: {i.get('source_pattern_id') or 'データなし'}",
            f"- 企画概要: {i.get('concept') or 'データなし'}",
            f"- 冒頭3秒（hook）: {i.get('hook') or 'データなし'}",
            f"- 構成: {i.get('structure') or 'データなし'}",
            f"- 必要素材: {i.get('required_materials') or 'データなし'}",
            f"- 必要人物: {i.get('required_people') or 'データなし'}",
            f"- 推奨尺: {i.get('recommended_duration') or 'データなし'}",
            f"- 推奨SNS: {i.get('recommended_platform') or 'データなし'}",
            f"- 狙う感情: {i.get('target_emotion') or 'データなし'}",
            f"- 主KPI: {i.get('primary_kpi') or 'データなし'}",
            f"- 難易度: {i.get('difficulty') or 'データなし'} / 5",
            f"- 費用感: {i.get('cost_level') or 'データなし'} / 5",
            f"- 成功仮説: {i.get('success_hypothesis') or 'データなし'}",
            f"- 注意点: {i.get('risks') or 'データなし'}",
            f"- 独自性: {i.get('originality_method') or 'データなし'}",
            "",
        ]
    return "\n".join(lines) + "\n"


def build_05_own_account_review(own_posts: list[dict], own_snapshots: list[dict]) -> str:
    lines = ["# 05. Own Account Review", ""]
    if not own_posts or not own_snapshots:
        lines.append("今週は分析可能な自社投稿データなし")
        return "\n".join(lines) + "\n"

    latest_by_post: dict[str, dict] = {}
    for s in own_snapshots:
        oid = s.get("own_post_id")
        if oid not in latest_by_post or (s.get("captured_at") or "") > (latest_by_post[oid].get("captured_at") or ""):
            latest_by_post[oid] = s

    views = [s.get("views") for s in latest_by_post.values() if s.get("views") is not None]
    med = median(views)
    lines.append(f"- 通常投稿中央値（views）: {format_number(med)}")

    best = max(latest_by_post.values(), key=lambda s: s.get("views") or 0, default=None)
    if best:
        best_post = next((p for p in own_posts if p["own_post_id"] == best["own_post_id"]), {})
        lines.append(f"- 最高投稿: `{best['own_post_id']}` {best_post.get('title') or ''} views={format_number(best.get('views'))}")

    if med:
        outperformers = [oid for oid, s in latest_by_post.items() if (s.get("views") or 0) >= med * 5]
        lines.append(f"- 通常比5倍以上の投稿数: {len(outperformers)}")

    lines += ["", "## 保存・シェア・非フォロワー到達・流入"]
    for field_name, label in [
        ("saves", "保存"), ("shares", "シェア"), ("non_follower_reach", "非フォロワー到達"),
        ("profile_visits", "プロフィール流入"), ("website_clicks", "サイト流入"),
        ("inquiries", "問い合わせ"), ("bookings", "予約"),
    ]:
        values = [s.get(field_name) for s in latest_by_post.values() if s.get(field_name) is not None]
        lines.append(f"- {label} 合計: {format_number(sum(values)) if values else 'データなし'}")

    lines += ["", "## 全国トレンドとの比較", "全国で伸びた型 vs 株式会社ミツワで実際に伸びた型の比較は、pattern_idの紐付けが十分に蓄積してから実施する。"]
    return "\n".join(lines) + "\n"


def write_appendix_csv(path: Path, candidates: list[dict]) -> None:
    columns = [
        "post_id", "platform", "canonical_url", "published_at", "research_priority_score",
        "outlier_multiplier", "buzz_label", "velocity_bucket", "target_value", "metric_field",
    ]
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        for c in candidates:
            writer.writerow({k: c.get(k) for k in columns})


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", default=None)
    parser.add_argument("--limit", type=int, default=None, help="defaults to research.deep_analysis_target")
    args = parser.parse_args()

    if not config.SQLITE_PATH.exists():
        print(f"{config.SQLITE_PATH} not found. Run scripts/rebuild_runtime_db.py first.")
        return 1

    project_cfg = config.load_project()
    limit = args.limit or project_cfg["research"]["deep_analysis_target"]

    runs = read_records(config.STORE_FILES["runs"])
    run = load_run(runs, args.run_id)
    posts = read_records(config.STORE_FILES["posts"])
    patterns = read_records(config.STORE_FILES["patterns"])
    ideas = sorted(read_records(config.STORE_FILES["ideas"]), key=lambda i: i.get("created_at") or "", reverse=True)
    own_posts = read_records(config.STORE_FILES["own_posts"])
    own_snapshots = read_records(config.STORE_FILES["own_post_snapshots"])
    issues = validation.validate_all()

    conn = database.connect()
    try:
        candidates = fetch_top_candidates(conn, limit)

        year, week = iso_year_week()
        out_dir = report_week_dir(year, week)

        write_report(out_dir / "00_run_status.md", build_00_run_status(run, posts, issues))
        write_report(out_dir / "01_executive_summary.md", build_01_executive_summary(
            posts, candidates, patterns, ideas, own_posts, own_snapshots
        ))
        write_report(out_dir / "02_top_posts.md", build_02_top_posts(conn, candidates))
        write_report(out_dir / "03_buzz_patterns.md", build_03_buzz_patterns(patterns))
        write_report(out_dir / "04_idea_cards.md", build_04_idea_cards(
            ideas, project_cfg["research"]["detailed_idea_target"]
        ))
        write_report(out_dir / "05_own_account_review.md", build_05_own_account_review(own_posts, own_snapshots))
        write_appendix_csv(out_dir / "appendix_candidates.csv", candidates)
    finally:
        conn.close()

    print(f"weekly report generated at {out_dir} (generated_at={now_iso()})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
