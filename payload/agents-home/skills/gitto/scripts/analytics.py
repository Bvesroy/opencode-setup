#!/usr/bin/env python3
"""gitsy analytics.py - Repository Performance & Analytics Engine.

Collects GitHub repository metrics via `gh` when available and authorized,
gracefully recording "unavailable" with reasons when offline or unauthenticated.
Appends validated snapshots to <project>/.gitsy/learning/metrics-history.json
and computes deltas, causation confidence, and recommended experiments.

Subcommands:
  collect   Collect current metrics snapshot and append to metrics-history.json
  report    Analyze metrics-history.json deltas, confidence, and experiment ideas
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import json
from datetime import datetime, timezone
from pathlib import Path

from gitsy_common import (
    die,
    emit,
    git,
    is_git_repo,
    load_json,
    parser,
    resolve_project_path,
    run,
    validate_against_schema,
    which,
)

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCHEMAS_DIR = SKILL_ROOT / "learning" / "schemas"


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _ensure_gitsy_gitignored(project_root: Path) -> None:
    gitignore = project_root / ".gitignore"
    existing = ""
    if gitignore.exists():
        existing = gitignore.read_text(encoding="utf-8", errors="replace")
        lines = [ln.strip() for ln in existing.splitlines()]
        if ".gitsy/" in lines or ".gitsy" in lines or "/.gitsy/" in lines:
            return
    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    gitignore.write_text(existing + f"{prefix}# Gitsy local learning & scratch state\n.gitsy/\n", encoding="utf-8")


def _readme_word_count(project_root: Path) -> int:
    for name in ("README.md", "README.rst", "README.txt", "README"):
        candidate = project_root / name
        if candidate.is_file():
            text = candidate.read_text(encoding="utf-8", errors="replace")
            return len(text.split())
    return 0


def _gh_json(args: list[str], cwd: Path) -> tuple[bool, object, str]:
    res = run(["gh", *args], cwd=cwd, timeout=20)
    if not res.ok:
        reason = (res.stderr or res.stdout or f"exit {res.code}").strip().splitlines()[0]
        return False, None, reason
    try:
        return True, json.loads(res.stdout), ""
    except json.JSONDecodeError as exc:
        return False, None, f"invalid JSON from gh: {exc}"


def _detect_slug(project_root: Path) -> tuple[str | None, str]:
    if not which("gh"):
        return None, "gh CLI not installed"
    if not is_git_repo(project_root):
        return None, "not a git repository"
    ok, data, reason = _gh_json(["repo", "view", "--json", "nameWithOwner"], project_root)
    if ok and isinstance(data, dict) and data.get("nameWithOwner"):
        return str(data["nameWithOwner"]), ""
    # Fallback to git remote parse if offline
    rem = git(project_root, "remote", "get-url", "origin")
    if rem.ok and "github.com" in rem.stdout:
        url = rem.stdout.strip().rstrip("/")
        if url.endswith(".git"):
            url = url[:-4]
        part = url.split("github.com")[-1].lstrip(":/")
        if "/" in part:
            return part, reason or "offline fallback"
    return None, reason or "unable to resolve GitHub repository"


def _collect_github_metrics(project_root: Path) -> dict:
    unavailable = lambda reason: {"status": "unavailable", "reason": reason}
    if not which("gh"):
        msg = "gh CLI not installed"
        return {
            "slug": None,
            "repo_view": unavailable(msg),
            "prs": unavailable(msg),
            "contributors": unavailable(msg),
            "releases": unavailable(msg),
            "workflow_runs": unavailable(msg),
            "traffic_views": unavailable(msg),
            "traffic_clones": unavailable(msg),
        }

    slug, slug_err = _detect_slug(project_root)
    metrics: dict = {"slug": slug}

    ok, repo_data, reason = _gh_json(
        ["repo", "view", "--json", "stargazerCount,forkCount,watchers,issues,isPrivate,nameWithOwner"],
        project_root,
    )
    if ok and isinstance(repo_data, dict):
        watchers = repo_data.get("watchers", {})
        issues = repo_data.get("issues", {})
        metrics["repo_view"] = {
            "status": "ok",
            "stars": int(repo_data.get("stargazerCount", 0) or 0),
            "forks": int(repo_data.get("forkCount", 0) or 0),
            "watchers": int(watchers.get("totalCount", 0) if isinstance(watchers, dict) else 0),
            "open_issues": int(issues.get("totalCount", 0) if isinstance(issues, dict) else 0),
        }
    else:
        metrics["repo_view"] = unavailable(reason or slug_err or "gh repo view failed")

    if not slug:
        for key in ("prs", "contributors", "releases", "workflow_runs", "traffic_views", "traffic_clones"):
            metrics[key] = unavailable(slug_err or "no GitHub slug")
        return metrics

    ok, prs, reason = _gh_json(["pr", "list", "--state", "open", "--json", "number"], project_root)
    metrics["prs"] = {"status": "ok", "open_count": len(prs)} if ok and isinstance(prs, list) else unavailable(reason)

    ok, contribs, reason = _gh_json(["api", f"repos/{slug}/contributors?per_page=100"], project_root)
    metrics["contributors"] = (
        {"status": "ok", "count": len(contribs)} if ok and isinstance(contribs, list) else unavailable(reason)
    )

    ok, releases, reason = _gh_json(["api", f"repos/{slug}/releases?per_page=30"], project_root)
    metrics["releases"] = (
        {"status": "ok", "count": len(releases)} if ok and isinstance(releases, list) else unavailable(reason)
    )

    ok, runs, reason = _gh_json(["api", f"repos/{slug}/actions/runs?per_page=20"], project_root)
    if ok and isinstance(runs, dict):
        wruns = runs.get("workflow_runs", [])
        completed = [r for r in wruns if r.get("status") == "completed"]
        passed = [r for r in completed if r.get("conclusion") == "success"]
        rate = round(len(passed) / len(completed), 3) if completed else None
        metrics["workflow_runs"] = {"status": "ok", "total_sampled": len(wruns), "ci_pass_rate": rate}
    else:
        metrics["workflow_runs"] = unavailable(reason)

    ok, views, reason = _gh_json(["api", f"repos/{slug}/traffic/views"], project_root)
    if ok and isinstance(views, dict):
        metrics["traffic_views"] = {
            "status": "ok",
            "views_14d": views.get("count"),
            "unique_visitors_14d": views.get("uniques"),
        }
    else:
        metrics["traffic_views"] = unavailable(reason)

    ok, clones, reason = _gh_json(["api", f"repos/{slug}/traffic/clones"], project_root)
    if ok and isinstance(clones, dict):
        metrics["traffic_clones"] = {"status": "ok", "clones_14d": clones.get("count")}
    else:
        metrics["traffic_clones"] = unavailable(reason)

    return metrics


def _compute_analysis(snapshots: list[dict]) -> dict:
    if not snapshots:
        return {
            "snapshot_count": 0,
            "deltas": None,
            "confidence": "none",
            "recommended_experiments": [
                "Collect an initial baseline snapshot and run quality_gate.py before making presentation changes."
            ],
        }

    latest = snapshots[-1]
    prev = snapshots[-2] if len(snapshots) >= 2 else None
    deltas = None
    if prev:
        deltas = {
            "stars": latest.get("stars", 0) - prev.get("stars", 0),
            "forks": latest.get("forks", 0) - prev.get("forks", 0),
            "open_issues": latest.get("open_issues", 0) - prev.get("open_issues", 0),
            "readme_word_count": latest.get("readme_word_count", 0) - prev.get("readme_word_count", 0),
        }

    confounders = latest.get("confounders", [])
    has_external_confounder = any(c != "none_observed" for c in confounders)
    if len(snapshots) < 2:
        confidence = "none"
    elif has_external_confounder:
        confidence = "low"
    elif len(snapshots) >= 3:
        confidence = "medium"
    else:
        confidence = "low"

    recs: list[str] = []
    if latest.get("readme_word_count", 0) < 150:
        recs.append("README word count is low (<150 words); test adding Quick Start + verified usage output.")
    if latest.get("ci_pass_rate") is not None and latest["ci_pass_rate"] < 0.8:
        recs.append("CI pass rate is below 80%; prioritize workflow reliability before discoverability changes.")
    if latest.get("broken_links_count", 0) > 0:
        recs.append("Fix broken local/README links and re-measure after 14 days.")
    if not recs:
        recs.append("Maintain single-change isolation and re-collect after a 14-day observation window.")

    return {
        "snapshot_count": len(snapshots),
        "deltas": deltas,
        "confidence": confidence,
        "confounders_active": confounders,
        "recommended_experiments": recs,
    }


def cmd_collect(args) -> int:
    project_root = resolve_project_path(args.project)
    if not project_root.exists():
        die(f"Project path does not exist: {project_root}")

    _ensure_gitsy_gitignored(project_root)
    l1 = project_root / ".gitsy" / "learning"
    l1.mkdir(parents=True, exist_ok=True)
    history_path = l1 / "metrics-history.json"
    history = load_json(history_path) if history_path.exists() else {"schema_version": "1.0.0", "snapshots": []}
    if not history:
        history = {"schema_version": "1.0.0", "snapshots": []}

    gh_metrics = _collect_github_metrics(project_root)
    rv = gh_metrics["repo_view"] if gh_metrics["repo_view"].get("status") == "ok" else {}
    tv = gh_metrics["traffic_views"] if gh_metrics["traffic_views"].get("status") == "ok" else {}
    tc = gh_metrics["traffic_clones"] if gh_metrics["traffic_clones"].get("status") == "ok" else {}
    wr = gh_metrics["workflow_runs"] if gh_metrics["workflow_runs"].get("status") == "ok" else {}

    confounders = [c.strip() for c in (args.confounders or "none_observed").split(",") if c.strip()]
    snapshot = {
        "captured_at": _now_iso(),
        "stars": int(rv.get("stars", 0)),
        "forks": int(rv.get("forks", 0)),
        "watchers": int(rv.get("watchers", 0)),
        "open_issues": int(rv.get("open_issues", 0)),
        "clones_14d": tc.get("clones_14d"),
        "views_14d": tv.get("views_14d"),
        "unique_visitors_14d": tv.get("unique_visitors_14d"),
        "ci_pass_rate": wr.get("ci_pass_rate"),
        "readme_word_count": _readme_word_count(project_root),
        "broken_links_count": 0,
        "confounders": confounders or ["none_observed"],
    }

    history.setdefault("snapshots", []).append(snapshot)
    errs = validate_against_schema(history, SCHEMAS_DIR / "metrics-history.schema.json")
    if errs:
        die(f"metrics-history.json validation failed: {errs}")
    history_path.write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    analysis = _compute_analysis(history["snapshots"])
    emit({
        "status": "collected",
        "metrics_history_path": str(history_path),
        "snapshot": snapshot,
        "github_collection": gh_metrics,
        "analysis": analysis,
    }, out_path=args.out)
    return 0


def cmd_report(args) -> int:
    project_root = resolve_project_path(args.project)
    if not project_root.exists():
        die(f"Project path does not exist: {project_root}")

    history_path = project_root / ".gitsy" / "learning" / "metrics-history.json"
    history = load_json(history_path) if history_path.exists() else {"schema_version": "1.0.0", "snapshots": []}
    snapshots = history.get("snapshots", [])
    analysis = _compute_analysis(snapshots)

    emit({
        "status": "reported",
        "metrics_history_path": str(history_path),
        "latest_snapshot": snapshots[-1] if snapshots else None,
        "analysis": analysis,
    }, out_path=args.out)
    return 0


def build_parser():
    p = parser(description="Gitsy Repository Performance & Analytics Engine")
    sub = p.add_subparsers(dest="command", required=True)

    p_collect = sub.add_parser("collect", help="Collect GitHub & local metrics into metrics-history.json")
    p_collect.add_argument("--project", required=True, help="Project path or name")
    p_collect.add_argument("--confounders", default="none_observed",
                           help="Comma-separated confounders (e.g. release_announcement,external_blog_post)")
    p_collect.add_argument("--out", default=None)

    p_report = sub.add_parser("report", help="Analyze metrics-history.json deltas and recommendations")
    p_report.add_argument("--project", required=True, help="Project path or name")
    p_report.add_argument("--out", default=None)

    return p


def main() -> int:
    args = build_parser().parse_args()
    if args.command == "collect":
        return cmd_collect(args)
    return cmd_report(args)


if __name__ == "__main__":
    raise SystemExit(main())
