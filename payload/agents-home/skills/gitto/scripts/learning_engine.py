#!/usr/bin/env python3
"""gitsy learning_engine.py - Two-Level Self-Learning Engine.

Separates project-local learning (Level 1: <project>/.gitsy/learning/) from
anonymized, cross-project skill knowledge (Level 2: <skill>/learning/).

Subcommands:
  init      Initialize Level 1 learning store and ensure .gitsy/ is gitignored
  consult   Read Level 2 knowledge-base, patterns, and Level 1 history for a project
  record    Record a Gitsy run, gate outcomes (G1-G20), and confounder metadata
  learn     Record a Level 1 lesson and optionally sanitize & promote to Level 2
  status    Show Level 2 and optional Level 1 learning store status
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from pathlib import Path

from gitsy_common import (
    GITTO_VERSION,
    die,
    emit,
    is_git_repo,
    load_json,
    parser,
    resolve_project_path,
    sanitize_for_global_learning,
    validate_against_schema,
)

SKILL_ROOT = Path(__file__).resolve().parent.parent
LEVEL2_DIR = SKILL_ROOT / "learning"
SCHEMAS_DIR = LEVEL2_DIR / "schemas"

GATE_RE = re.compile(r"^G([1-9]|1[0-9]|20)$")

CONFOUNDER_DEFAULTS = {
    "repo_age_days": None,
    "external_promotion": "none",
    "release_timing": "none",
    "observation_window_days": 0,
}

PROJECT_TYPES = (
    "cli", "web-app", "desktop-app", "ai-agent", "ml", "robotics",
    "api-sdk", "library", "infra", "research", "dev-tool", "other",
)


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _level1_dir(project_root: Path) -> Path:
    return project_root / ".gitsy" / "learning"


def _ensure_gitsy_gitignored(project_root: Path) -> dict:
    """Surgically ensure `.gitsy/` is ignored in `<project>/.gitignore` before writing."""
    gitignore = project_root / ".gitignore"
    existing = ""
    if gitignore.exists():
        existing = gitignore.read_text(encoding="utf-8", errors="replace")
        lines = [ln.strip() for ln in existing.splitlines()]
        if ".gitsy/" in lines or ".gitsy" in lines or "/.gitsy/" in lines:
            return {"updated": False, "path": str(gitignore), "rule": ".gitsy/"}

    prefix = "" if (not existing or existing.endswith("\n")) else "\n"
    addition = f"{prefix}# Gitsy local learning & scratch state\n.gitsy/\n"
    gitignore.write_text(existing + addition, encoding="utf-8")
    return {"updated": True, "path": str(gitignore), "rule": ".gitsy/"}


def _anonymized_project_id(project_root: Path) -> str:
    digest = hashlib.sha256(str(project_root.resolve()).encode("utf-8")).hexdigest()[:12]
    return f"proj-{digest}"


def _detect_languages(project_root: Path) -> list[str]:
    markers = {
        "pyproject.toml": "Python",
        "setup.py": "Python",
        "requirements.txt": "Python",
        "package.json": "JavaScript/TypeScript",
        "tsconfig.json": "TypeScript",
        "Cargo.toml": "Rust",
        "go.mod": "Go",
        "Package.swift": "Swift",
        "pom.xml": "Java",
        "Gemfile": "Ruby",
    }
    found: list[str] = []
    for filename, lang in markers.items():
        if (project_root / filename).exists() and lang not in found:
            found.append(lang)
    return found


def _infer_project_type(project_root: Path, requested: str | None = None) -> str:
    if requested and requested in PROJECT_TYPES:
        return requested
    if (project_root / "pyproject.toml").exists() or (project_root / "Cargo.toml").exists():
        return "cli"
    if (project_root / "package.json").exists():
        return "web-app"
    return "other"


def _validate_and_write(path: Path, data: dict, schema_name: str) -> list[str]:
    schema_path = SCHEMAS_DIR / schema_name
    errors = validate_against_schema(data, schema_path)
    if errors:
        return errors
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return []


def _ensure_level1_files(project_root: Path, project_type: str | None = None,
                         visibility: str = "private") -> dict:
    gitignore_res = _ensure_gitsy_gitignored(project_root)
    l1 = _level1_dir(project_root)
    l1.mkdir(parents=True, exist_ok=True)

    now = _now_iso()
    created: list[str] = []
    validation_errors: list[str] = []

    has_ci = (project_root / ".github" / "workflows").is_dir()
    profile_path = l1 / "project-profile.json"
    if not profile_path.exists():
        profile = {
            "schema_version": "1.0.0",
            "project_id": _anonymized_project_id(project_root),
            "project_type": _infer_project_type(project_root, project_type),
            "languages": _detect_languages(project_root),
            "frameworks": [],
            "package_managers": [],
            "license": "LICENSE" if (project_root / "LICENSE").exists() else None,
            "visibility": visibility,
            "has_ci": has_ci,
            "has_releases": False,
            "updated_at": now,
        }
        errs = _validate_and_write(profile_path, profile, "project-profile.schema.json")
        validation_errors.extend(errs)
        if not errs:
            created.append(profile_path.name)

    defaults = [
        ("publishing-history.json", {"schema_version": "1.0.0", "runs": []}, "publishing-history.schema.json"),
        ("metrics-history.json", {"schema_version": "1.0.0", "snapshots": []}, "metrics-history.schema.json"),
        ("experiments.json", {"schema_version": "1.0.0", "experiments": []}, "experiments.schema.json"),
        ("lessons.json", {"schema_version": "1.0.0", "lessons": []}, "lessons.schema.json"),
        ("improvement-backlog.json", {"schema_version": "1.0.0", "items": []}, "improvement-backlog.schema.json"),
    ]
    for filename, payload, schema_name in defaults:
        target = l1 / filename
        if not target.exists():
            errs = _validate_and_write(target, payload, schema_name)
            validation_errors.extend(errs)
            if not errs:
                created.append(filename)

    return {
        "level1_dir": str(l1),
        "gitignore": gitignore_res,
        "created": created,
        "validation_errors": validation_errors,
    }


def _split_csv(raw: str | None) -> list[str]:
    if not raw:
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


def _sanitize_project_text(text: str, project_root: Path) -> str:
    """Apply global sanitization and strip project directory / repo identifiers."""
    cleaned = sanitize_for_global_learning(text)
    proj_name = project_root.resolve().name
    if proj_name and len(proj_name) >= 3:
        cleaned = re.sub(rf"\b{re.escape(proj_name)}\b", "<project>", cleaned)
    return cleaned


def cmd_init(args) -> int:
    project_root = resolve_project_path(args.project)
    if not project_root.exists():
        die(f"Project path does not exist: {project_root}")
    res = _ensure_level1_files(project_root, args.project_type, args.visibility)
    if res["validation_errors"]:
        die(f"Schema validation failed: {res['validation_errors']}")
    emit({
        "status": "initialized",
        "is_git_repo": is_git_repo(project_root),
        **res,
    }, out_path=args.out)
    return 0


def cmd_consult(args) -> int:
    project_root = resolve_project_path(args.project)
    if not project_root.exists():
        die(f"Project path does not exist: {project_root}")

    l1 = _level1_dir(project_root)
    profile = load_json(l1 / "project-profile.json") if (l1 / "project-profile.json").exists() else {}
    ptype = args.project_type or profile.get("project_type") or _infer_project_type(project_root)

    kb = load_json(LEVEL2_DIR / "knowledge-base.json")
    patterns_doc = load_json(LEVEL2_DIR / "patterns.json")
    strategy = kb.get("project_types", {}).get(ptype, {})
    applicable_patterns = [
        p for p in patterns_doc.get("patterns", [])
        if "all" in p.get("applies_to", []) or ptype in p.get("applies_to", [])
    ]

    l1_history = load_json(l1 / "publishing-history.json") if (l1 / "publishing-history.json").exists() else {}
    l1_lessons = load_json(l1 / "lessons.json") if (l1 / "lessons.json").exists() else {}

    emit({
        "project_type": ptype,
        "level1_initialized": l1.is_dir(),
        "level1_summary": {
            "runs_recorded": len(l1_history.get("runs", [])),
            "lessons_recorded": len(l1_lessons.get("lessons", [])),
        },
        "level2_strategy": strategy,
        "applicable_patterns": applicable_patterns,
        "confounder_policy": {
            "tracked_fields": list(CONFOUNDER_DEFAULTS.keys()),
            "rule": "Correlation is never treated as causation; log confounders and require >=14d window and multi-repo evidence before promoting.",
        },
    }, out_path=args.out)
    return 0


def cmd_record(args) -> int:
    project_root = resolve_project_path(args.project)
    if not project_root.exists():
        die(f"Project path does not exist: {project_root}")

    init_res = _ensure_level1_files(project_root, visibility=args.visibility)
    if init_res["validation_errors"]:
        die(f"Schema validation failed during init: {init_res['validation_errors']}")

    gates_passed = _split_csv(args.gates_passed)
    gates_failed = _split_csv(args.gates_failed)
    for g in gates_passed + gates_failed:
        if not GATE_RE.match(g):
            die(f"Invalid gate ID '{g}'. Expected G1..G20.")

    confounders = {
        "repo_age_days": args.repo_age_days,
        "external_promotion": args.external_promotion or "none",
        "release_timing": args.release_timing or "none",
        "observation_window_days": args.observation_window_days if args.observation_window_days is not None else 0,
    }

    confounder_note = (
        f"confounders: repo_age_days={confounders['repo_age_days']}, "
        f"external_promotion={confounders['external_promotion']}, "
        f"release_timing={confounders['release_timing']}, "
        f"observation_window_days={confounders['observation_window_days']}"
    )
    notes = f"{args.notes} | {confounder_note}" if args.notes else confounder_note

    l1 = _level1_dir(project_root)
    history_path = l1 / "publishing-history.json"
    history = load_json(history_path) or {"schema_version": "1.0.0", "runs": []}

    run_entry = {
        "run_id": f"run-{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:6]}",
        "timestamp": _now_iso(),
        "gitsy_version": GITTO_VERSION,
        "action": args.action,
        "visibility": args.visibility,
        "gates_passed": list(dict.fromkeys(gates_passed)),
        "gates_failed": list(dict.fromkeys(gates_failed)),
        "artifacts_generated": _split_csv(args.artifacts),
        "release_tag": args.release_tag,
        "notes": notes,
    }
    history.setdefault("runs", []).append(run_entry)
    errs = _validate_and_write(history_path, history, "publishing-history.schema.json")
    if errs:
        die(f"publishing-history.json validation failed: {errs}")

    emit({
        "status": "recorded",
        "run": run_entry,
        "confounders": confounders,
        "total_runs": len(history["runs"]),
    }, out_path=args.out)
    return 0


def cmd_learn(args) -> int:
    project_root = resolve_project_path(args.project)
    if not project_root.exists():
        die(f"Project path does not exist: {project_root}")

    init_res = _ensure_level1_files(project_root)
    if init_res["validation_errors"]:
        die(f"Schema validation failed during init: {init_res['validation_errors']}")

    l1 = _level1_dir(project_root)
    lessons_path = l1 / "lessons.json"
    lessons_doc = load_json(lessons_path) or {"schema_version": "1.0.0", "lessons": []}

    if not args.lesson:
        emit({
            "status": "listed",
            "count": len(lessons_doc.get("lessons", [])),
            "lessons": lessons_doc.get("lessons", []),
        }, out_path=args.out)
        return 0

    lesson_id = f"L-{len(lessons_doc.get('lessons', [])) + 1:03d}-{uuid.uuid4().hex[:4]}"
    raw_lesson = {
        "lesson_id": lesson_id,
        "date": _today_iso(),
        "scope": "project-local",
        "category": args.category,
        "severity": args.severity,
        "summary": args.lesson,
        "root_cause": args.root_cause or "Observed during Gitsy run; pending deeper root-cause analysis.",
        "actionable_rule": args.actionable_rule or args.lesson,
        "evidence": "Recorded via learning_engine.py",
        "sanitized": False,
    }

    lessons_doc.setdefault("lessons", []).append(raw_lesson)
    errs = _validate_and_write(lessons_path, lessons_doc, "lessons.schema.json")
    if errs:
        die(f"lessons.json validation failed: {errs}")

    promoted = False
    sanitized_entry = None
    if args.promote:
        sanitized_entry = sanitize_for_global_learning({
            **raw_lesson,
            "scope": "global",
            "summary": _sanitize_project_text(raw_lesson["summary"], project_root),
            "root_cause": _sanitize_project_text(raw_lesson["root_cause"], project_root),
            "actionable_rule": _sanitize_project_text(raw_lesson["actionable_rule"], project_root),
            "sanitized": True,
        })
        l2_errs = validate_against_schema(
            {"schema_version": "1.0.0", "lessons": [sanitized_entry]},
            SCHEMAS_DIR / "lessons.schema.json",
        )
        if l2_errs:
            die(f"Level 2 lesson schema validation failed: {l2_errs}")

        lessons_md = LEVEL2_DIR / "lessons.md"
        existing_md = lessons_md.read_text(encoding="utf-8") if lessons_md.exists() else "# Gitsy Global Lessons Learned\n\n"
        block = (
            f"\n## {sanitized_entry['lesson_id']}: {sanitized_entry['summary']}\n"
            f"- **Date**: {sanitized_entry['date']}\n"
            f"- **Category**: `{sanitized_entry['category']}`\n"
            f"- **Severity**: `{sanitized_entry['severity']}`\n"
            f"- **Summary**: {sanitized_entry['summary']}\n"
            f"- **Root Cause**: {sanitized_entry['root_cause']}\n"
            f"- **Actionable Rule**: {sanitized_entry['actionable_rule']}\n"
        )
        lessons_md.write_text(existing_md.rstrip() + "\n" + block, encoding="utf-8")
        promoted = True

    emit({
        "status": "learned",
        "level1_lesson": raw_lesson,
        "promoted_to_level2": promoted,
        "sanitized_level2_lesson": sanitized_entry,
    }, out_path=args.out)
    return 0


def cmd_status(args) -> int:
    kb = load_json(LEVEL2_DIR / "knowledge-base.json")
    patterns = load_json(LEVEL2_DIR / "patterns.json")
    exps = load_json(LEVEL2_DIR / "experiments.json")
    tools = load_json(LEVEL2_DIR / "tool-discoveries.json")

    result: dict = {
        "level2": {
            "dir": str(LEVEL2_DIR),
            "project_types_covered": sorted(kb.get("project_types", {}).keys()),
            "patterns_count": len(patterns.get("patterns", [])),
            "experiments_count": len(exps.get("experiments", [])),
            "tools_catalogued": len(tools.get("tools", [])),
            "schemas": sorted(p.name for p in SCHEMAS_DIR.glob("*.schema.json")),
        }
    }

    if args.project:
        project_root = resolve_project_path(args.project)
        l1 = _level1_dir(project_root)
        result["level1"] = {
            "dir": str(l1),
            "initialized": l1.is_dir(),
            "files": sorted(p.name for p in l1.glob("*.json")) if l1.is_dir() else [],
        }

    emit(result, out_path=args.out)
    return 0


def build_parser():
    p = parser(description="Gitsy Two-Level Self-Learning Engine")
    sub = p.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Initialize Level 1 learning store for a project")
    p_init.add_argument("--project", required=True, help="Project path or name")
    p_init.add_argument("--project-type", choices=PROJECT_TYPES, default=None)
    p_init.add_argument("--visibility", choices=("private", "public", "internal"), default="private")
    p_init.add_argument("--out", default=None)

    p_consult = sub.add_parser("consult", help="Consult Level 2 knowledge and Level 1 history")
    p_consult.add_argument("--project", required=True, help="Project path or name")
    p_consult.add_argument("--project-type", choices=PROJECT_TYPES, default=None)
    p_consult.add_argument("--out", default=None)

    p_record = sub.add_parser("record", help="Record a Gitsy run and gate results (G1-G20)")
    p_record.add_argument("--project", required=True, help="Project path or name")
    p_record.add_argument("--action", required=True,
                          choices=("audit", "initial-publish", "update", "release", "security-hardening"))
    p_record.add_argument("--visibility", choices=("private", "public", "internal"), default="private")
    p_record.add_argument("--gates-passed", default="", help="Comma-separated gate IDs (G1..G20)")
    p_record.add_argument("--gates-failed", default="", help="Comma-separated gate IDs (G1..G20)")
    p_record.add_argument("--artifacts", default="", help="Comma-separated artifact paths")
    p_record.add_argument("--release-tag", default=None)
    p_record.add_argument("--notes", default="")
    p_record.add_argument("--repo-age-days", type=int, default=None)
    p_record.add_argument("--external-promotion", default="none")
    p_record.add_argument("--release-timing", default="none")
    p_record.add_argument("--observation-window-days", type=int, default=0)
    p_record.add_argument("--out", default=None)

    p_learn = sub.add_parser("learn", help="Record a lesson in Level 1 and optionally promote to Level 2")
    p_learn.add_argument("--project", required=True, help="Project path or name")
    p_learn.add_argument("--lesson", default=None, help="Lesson summary (omit to list Level 1 lessons)")
    p_learn.add_argument("--category", default="workflow",
                         choices=("security", "documentation", "visuals", "release",
                                  "ci", "workflow", "privacy", "discoverability"))
    p_learn.add_argument("--severity", default="medium",
                         choices=("info", "low", "medium", "high", "critical"))
    p_learn.add_argument("--root-cause", default=None)
    p_learn.add_argument("--actionable-rule", default=None)
    p_learn.add_argument("--promote", action="store_true",
                         help="Sanitize and promote lesson to Level 2 (learning/lessons.md)")
    p_learn.add_argument("--out", default=None)

    p_status = sub.add_parser("status", help="Show Level 2 and optional Level 1 learning status")
    p_status.add_argument("--project", default=None, help="Optional project path or name")
    p_status.add_argument("--out", default=None)

    return p


def main() -> int:
    args = build_parser().parse_args()
    handlers = {
        "init": cmd_init,
        "consult": cmd_consult,
        "record": cmd_record,
        "learn": cmd_learn,
        "status": cmd_status,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
