#!/usr/bin/env python3
"""gitsy / gitto gitto_cli.py - Unified Command Dispatcher (v2.0.0).

Commands:
  run        Full end-to-end orchestration pipeline
  audit      Read-only discovery, security, discoverability, README, presentation & G1-G20 gate
  optimize   Apply safe hygiene/ignorefix, branding/discoverability/presentation & local learning
  publish    Quality gate + intelligent publishing plan (and optional --draft-promo)
  release    Release plan & notes (packaging/checksums when --execute)
  analytics  Project metrics, repo stats, gate summary & learning history
  learn      Inspect or record sanitized learning state
  improve    Inspect pending & completed skill improvements
  status     Report Gitto 2.0.0 status, DEFAULT_PROJECTS_ROOT, learning, G1-G20, OSS tools & backlog
  verify     Run quality_gate + link_check + git_sync verify

Usage:
  python3 scripts/run.py gitto_cli.py status
  python3 scripts/run.py gitto_cli.py audit --project ~/Developer/MyProject [--out audit.json]
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from gitsy_common import (
    DEFAULT_PROJECTS_ROOT,
    GITTO_VERSION,
    die,
    emit,
    is_git_repo,
    load_json,
    parser,
    read_text,
    resolve_project_path,
    sanitize_for_global_learning,
    which,
)

SKILL_ROOT = Path(__file__).resolve().parent.parent
LEARNING_DIR = SKILL_ROOT / "learning"


def _require_project(raw: str | None) -> Path:
    if not raw:
        die("--project is required for this command")
    root = resolve_project_path(raw)
    if not root.is_dir():
        die(f"project directory not found: {root}")
    return root


def _load_tool_discoveries() -> list[dict]:
    data = load_json(LEARNING_DIR / "tool-discoveries.json")
    tools = data.get("tools", []) if isinstance(data, dict) else []
    enriched = []
    for t in tools:
        tid = t.get("id", "")
        enriched.append({
            "id": tid,
            "name": t.get("name", tid),
            "category": t.get("category", ""),
            "license": t.get("license", ""),
            "integration_status": t.get("integration_status", ""),
            "installed_locally": bool(tid and which(tid)),
        })
    return enriched


def _load_pending_improvements() -> dict:
    backlog = load_json(LEARNING_DIR / "improvement-backlog.json")
    items = backlog.get("items", []) if isinstance(backlog, dict) else []
    pending = [i for i in items if isinstance(i, dict) and i.get("status") in ("pending", "proposed", "open")]
    experiments = load_json(LEARNING_DIR / "experiments.json")
    exp_list = experiments.get("experiments", []) if isinstance(experiments, dict) else []
    log_path = LEARNING_DIR / "improvement-log.md"
    return {
        "backlog_present": (LEARNING_DIR / "improvement-backlog.json").is_file(),
        "pending_count": len(pending),
        "pending_items": pending,
        "experiments_count": len(exp_list),
        "improvement_log": str(log_path) if log_path.is_file() else None,
    }


def _learning_status(project_root: Path | None = None) -> dict:
    kb = load_json(LEARNING_DIR / "knowledge-base.json")
    patterns = load_json(LEARNING_DIR / "patterns.json")
    status = {
        "global_learning_dir": str(LEARNING_DIR),
        "knowledge_base_project_types": len((kb.get("project_types") or {}) if isinstance(kb, dict) else {}),
        "patterns_loaded": bool(patterns),
        "schemas_count": len(list((LEARNING_DIR / "schemas").glob("*.schema.json"))) if (LEARNING_DIR / "schemas").is_dir() else 0,
    }
    if project_root and project_root.is_dir():
        local_dir = project_root / ".gitsy" / "learning"
        status["project_local_dir"] = str(local_dir)
        status["project_local_exists"] = local_dir.is_dir()
        status["project_local_files"] = sorted(p.name for p in local_dir.glob("*.json")) if local_dir.is_dir() else []
    return status


def cmd_status(args) -> int:
    from quality_gate import GATE_DEFINITIONS

    project_root = resolve_project_path(args.project) if getattr(args, "project", None) else None
    report = {
        "command": "status",
        "gitto_version": GITTO_VERSION,
        "DEFAULT_PROJECTS_ROOT": DEFAULT_PROJECTS_ROOT,
        "learning_status": _learning_status(project_root),
        "quality_gates": GATE_DEFINITIONS,
        "discovered_oss_tools": _load_tool_discoveries(),
        "pending_improvements": _load_pending_improvements(),
    }
    emit(report, args.out or None)
    return 0


def _run_audit_dict(root: Path, require_remote: bool = False, require_license: bool = False) -> dict:
    from project_scan import scan as scan_project
    from secret_scan import scan_secrets
    from branding_scan import scan_branding
    from quality_gate import run_gate, _read_manifest_metadata, find_readme, gate_g2, gate_g10

    discovery = scan_project(root, deep=False)
    security = scan_secrets(root, history=False)
    presentation = scan_branding(root)
    gate = run_gate(root, require_remote=require_remote, require_license=require_license)
    readme = find_readme(root)
    discoverability = _read_manifest_metadata(root)
    readme_audit = {
        "readme": gate.get("readme"),
        "g2": gate_g2(root, readme),
        "g10": gate_g10(root, readme),
    }
    return {
        "command": "audit",
        "gitto_version": GITTO_VERSION,
        "project": str(root),
        "discovery": discovery,
        "security": security,
        "discoverability": discoverability,
        "readme_audit": readme_audit,
        "presentation": presentation,
        "quality_gate": gate,
    }


def cmd_audit(args) -> int:
    root = _require_project(args.project)
    report = _run_audit_dict(root, require_remote=args.require_remote, require_license=args.require_license)
    emit(report, args.out or None)
    if args.soft:
        return 0
    return 0 if report["quality_gate"]["verdict"] == "PASS" else 1


def _update_local_learning(root: Path, scan_info: dict, gate_info: dict, dry_run: bool) -> dict:
    local_dir = root / ".gitsy" / "learning"
    profile_path = local_dir / "project-profile.json"
    profile = sanitize_for_global_learning({
        "schema_version": "1.0.0",
        "updated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project_name": scan_info.get("name") or root.name,
        "app_type": scan_info.get("app_type") or "library",
        "languages": scan_info.get("languages") or [],
        "last_gate_verdict": gate_info.get("verdict"),
        "last_gate_summary": gate_info.get("summary"),
    })
    if dry_run:
        return {"written": False, "dry_run": True, "target": str(profile_path), "profile": profile}
    local_dir.mkdir(parents=True, exist_ok=True)
    profile_path.write_text(json.dumps(profile, indent=2) + "\n", encoding="utf-8")
    return {"written": True, "dry_run": False, "target": str(profile_path), "profile": profile}


def cmd_optimize(args) -> int:
    from ignorefix import apply_gitignore
    from branding_scan import scan_branding
    from project_scan import scan as scan_project
    from quality_gate import run_gate, _read_manifest_metadata

    root = _require_project(args.project)
    ignore_res = apply_gitignore(root, dry_run=args.dry_run)
    branding_res = scan_branding(root)
    discoverability = _read_manifest_metadata(root)
    scan_info = scan_project(root, deep=False)
    gate_info = run_gate(root, require_remote=False, require_license=False)
    learning_res = _update_local_learning(root, scan_info, gate_info, dry_run=args.dry_run)

    report = {
        "command": "optimize",
        "gitto_version": GITTO_VERSION,
        "project": str(root),
        "dry_run": args.dry_run,
        "ignorefix": ignore_res,
        "branding_scan": branding_res,
        "discoverability": discoverability,
        "presentation": {
            "findings_count": len(branding_res.get("findings", [])),
            "summary": branding_res.get("summary", {}),
        },
        "learning_engine": learning_res,
    }
    emit(report, args.out or None)
    return 0


def cmd_publish(args) -> int:
    from publishing_plan import build_plan
    from quality_gate import run_gate

    root = _require_project(args.project)
    gate = run_gate(root, require_remote=args.require_remote, require_license=args.require_license)
    plan = build_plan(root, draft_promo=args.draft_promo)
    report = {
        "command": "publish",
        "gitto_version": GITTO_VERSION,
        "project": str(root),
        "quality_gate": gate,
        "publishing_plan": plan,
        "executed_remote_push": False,
        "note": "Remote creation/push/release requires explicit user authorization.",
    }
    emit(report, args.out or None)
    if args.soft:
        return 0
    return 0 if gate["verdict"] == "PASS" else 1


def cmd_release(args) -> int:
    from release import plan as plan_release, notes as release_notes

    root = _require_project(args.project)
    rel_plan = plan_release(root, version=args.version or "", bump_kind=args.bump or "")
    target_ver = rel_plan.get("next_version") or rel_plan.get("proposed_version") or args.version or "0.1.0"
    rel_notes = release_notes(root, version=target_ver)
    report = {
        "command": "release",
        "gitto_version": GITTO_VERSION,
        "project": str(root),
        "release_plan": rel_plan,
        "release_notes": rel_notes,
        "published": False,
        "note": "Use scripts/release.py with explicit authorization to tag/package/publish.",
    }
    emit(report, args.out or None)
    return 0


def cmd_analytics(args) -> int:
    from project_scan import scan as scan_project
    from quality_gate import run_gate
    from git_sync import status as git_status

    root = _require_project(args.project)
    scan_info = scan_project(root, deep=False)
    gate_info = run_gate(root, require_remote=False, require_license=False)
    g_status = git_status(root) if is_git_repo(root) else {"is_git_repo": False}
    metrics_history = load_json(root / ".gitsy" / "learning" / "metrics-history.json")
    report = {
        "command": "analytics",
        "gitto_version": GITTO_VERSION,
        "project": str(root),
        "app_type": scan_info.get("app_type"),
        "languages": scan_info.get("languages", []),
        "git_status": g_status,
        "quality_gate_summary": gate_info.get("summary"),
        "verdict": gate_info.get("verdict"),
        "metrics_history": metrics_history if metrics_history else None,
    }
    emit(report, args.out or None)
    return 0


def cmd_learn(args) -> int:
    project_root = resolve_project_path(args.project) if getattr(args, "project", None) else None
    report = {
        "command": "learn",
        "gitto_version": GITTO_VERSION,
        "learning_status": _learning_status(project_root),
        "lessons_file": str(LEARNING_DIR / "lessons.md") if (LEARNING_DIR / "lessons.md").is_file() else None,
    }
    if project_root and project_root.is_dir() and args.record:
        from project_scan import scan as scan_project
        from quality_gate import run_gate
        scan_info = scan_project(project_root, deep=False)
        gate_info = run_gate(project_root, require_remote=False, require_license=False)
        report["recorded"] = _update_local_learning(project_root, scan_info, gate_info, dry_run=False)
    emit(report, args.out or None)
    return 0


def cmd_improve(args) -> int:
    log_text = read_text(LEARNING_DIR / "improvement-log.md") if (LEARNING_DIR / "improvement-log.md").is_file() else ""
    report = {
        "command": "improve",
        "gitto_version": GITTO_VERSION,
        "pending_improvements": _load_pending_improvements(),
        "recent_log_lines": log_text.splitlines()[:25],
    }
    emit(report, args.out or None)
    return 0


def _run_verify_dict(root: Path, require_remote: bool = False, require_license: bool = False) -> dict:
    from quality_gate import run_gate
    from link_check import check_links
    from git_sync import verify as git_verify

    gate = run_gate(root, require_remote=require_remote, require_license=require_license)
    links = check_links(root, remote=False)
    git_res = git_verify(root, fetch=False) if is_git_repo(root) else {"ok": False, "blocked": "not a git repository"}
    return {
        "command": "verify",
        "gitto_version": GITTO_VERSION,
        "project": str(root),
        "quality_gate": gate,
        "link_check": links,
        "git_verify": git_res,
        "verdict": gate["verdict"],
    }


def cmd_verify(args) -> int:
    root = _require_project(args.project)
    report = _run_verify_dict(root, require_remote=args.require_remote, require_license=args.require_license)
    emit(report, args.out or None)
    if args.soft:
        return 0
    return 0 if report["verdict"] == "PASS" else 1


def cmd_run(args) -> int:
    from publishing_plan import build_plan

    root = _require_project(args.project)
    audit_res = _run_audit_dict(root, require_remote=args.require_remote, require_license=args.require_license)
    plan_res = build_plan(root, draft_promo=args.draft_promo)
    verify_res = _run_verify_dict(root, require_remote=args.require_remote, require_license=args.require_license)

    report = {
        "command": "run",
        "gitto_version": GITTO_VERSION,
        "project": str(root),
        "dry_run": args.dry_run,
        "audit": audit_res,
        "publishing_plan": plan_res,
        "verify": verify_res,
        "verdict": verify_res["verdict"],
    }
    emit(report, args.out or None)
    if args.soft:
        return 0
    return 0 if report["verdict"] == "PASS" else 1


def _add_common_project_flags(sub, required: bool = True) -> None:
    sub.add_argument("--project", required=required, default="", help="Project path or name")
    sub.add_argument("--out", default="", help="Write JSON output to path")


def main(argv=None) -> int:
    ap = parser(description="gitto unified command dispatcher (v2.0.0)")
    subparsers = ap.add_subparsers(dest="command", required=True)

    p_run = subparsers.add_parser("run", help="Full end-to-end orchestration pipeline")
    _add_common_project_flags(p_run, required=True)
    p_run.add_argument("--dry-run", action="store_true")
    p_run.add_argument("--draft-promo", action="store_true")
    p_run.add_argument("--require-remote", action="store_true")
    p_run.add_argument("--require-license", action="store_true")
    p_run.add_argument("--soft", action="store_true")
    p_run.set_defaults(func=cmd_run)

    p_audit = subparsers.add_parser("audit", help="Read-only discovery, security, docs & G1-G20 gate")
    _add_common_project_flags(p_audit, required=True)
    p_audit.add_argument("--require-remote", action="store_true")
    p_audit.add_argument("--require-license", action="store_true")
    p_audit.add_argument("--soft", action="store_true")
    p_audit.set_defaults(func=cmd_audit)

    p_opt = subparsers.add_parser("optimize", help="Run ignorefix, branding, discoverability & local learning")
    _add_common_project_flags(p_opt, required=True)
    p_opt.add_argument("--dry-run", action="store_true")
    p_opt.set_defaults(func=cmd_optimize)

    p_pub = subparsers.add_parser("publish", help="Run quality gate + intelligent publishing plan")
    _add_common_project_flags(p_pub, required=True)
    p_pub.add_argument("--draft-promo", action="store_true")
    p_pub.add_argument("--require-remote", action="store_true")
    p_pub.add_argument("--require-license", action="store_true")
    p_pub.add_argument("--soft", action="store_true")
    p_pub.set_defaults(func=cmd_publish)

    p_rel = subparsers.add_parser("release", help="Plan release version and notes")
    _add_common_project_flags(p_rel, required=True)
    p_rel.add_argument("--version", default="")
    p_rel.add_argument("--bump", default="")
    p_rel.set_defaults(func=cmd_release)

    p_ana = subparsers.add_parser("analytics", help="Project metrics and gate summary")
    _add_common_project_flags(p_ana, required=True)
    p_ana.set_defaults(func=cmd_analytics)

    p_learn = subparsers.add_parser("learn", help="Inspect or record sanitized learning state")
    _add_common_project_flags(p_learn, required=False)
    p_learn.add_argument("--record", action="store_true")
    p_learn.set_defaults(func=cmd_learn)

    p_imp = subparsers.add_parser("improve", help="Inspect pending and completed improvements")
    p_imp.add_argument("--out", default="", help="Write JSON output to path")
    p_imp.set_defaults(func=cmd_improve)

    p_status = subparsers.add_parser("status", help="Report Gitto 2.0.0 status, gates, tools & learning")
    _add_common_project_flags(p_status, required=False)
    p_status.set_defaults(func=cmd_status)

    p_ver = subparsers.add_parser("verify", help="Run quality_gate + link_check + git_sync verify")
    _add_common_project_flags(p_ver, required=True)
    p_ver.add_argument("--require-remote", action="store_true")
    p_ver.add_argument("--require-license", action="store_true")
    p_ver.add_argument("--soft", action="store_true")
    p_ver.set_defaults(func=cmd_verify)

    args = ap.parse_args(argv)
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
