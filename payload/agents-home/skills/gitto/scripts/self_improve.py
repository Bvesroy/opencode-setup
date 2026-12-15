#!/usr/bin/env python3
"""gitsy self_improve.py - Self-Modification & Continuous Skill Improvement.

Analyzes Level 2 learning artifacts and skill health, proposes risk-tiered
improvements, and enforces strict safety gates before applying any change.

Risk Policy:
  low-risk     Auto-apply allowed ONLY after `tests/selftest.py` passes
  medium-risk  Blocked unless `--approved` is explicitly passed (and selftest passes)
  high-risk    NEVER auto-applied; requires manual engineering review

Subcommands:
  analyze   Inspect Level 2 schemas, learning files, and skill health
  propose   Generate risk-tiered improvement proposals
  apply     Apply an eligible improvement item after selftest verification
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import sys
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
)

SKILL_ROOT = Path(__file__).resolve().parent.parent
LEARNING_DIR = SKILL_ROOT / "learning"
SCHEMAS_DIR = LEARNING_DIR / "schemas"
IMPROVEMENT_LOG = LEARNING_DIR / "improvement-log.md"
SELFTEST_PATH = SKILL_ROOT / "tests" / "selftest.py"

RISK_TIERS = ("low-risk", "medium-risk", "high-risk")

BUILTIN_PROPOSALS = [
    {
        "item_id": "IMP-L2-SCHEMA-VERIFY",
        "title": "Verify Level 2 learning artifacts against JSON schemas",
        "description": "Validate all Level 2 JSON documents against learning/schemas/*.schema.json and log verification in improvement-log.md.",
        "category": "schema",
        "risk_tier": "low-risk",
        "target_files": ["learning/improvement-log.md"],
        "evidence": "Automated schema validation + selftest.py verification.",
    },
    {
        "item_id": "IMP-L2-PATTERN-SYNC",
        "title": "Promote validated multi-repo pattern to Level 2 patterns.json",
        "description": "Add a verified cross-project presentation or workflow pattern to learning/patterns.json.",
        "category": "documentation",
        "risk_tier": "medium-risk",
        "target_files": ["learning/patterns.json", "learning/improvement-log.md"],
        "evidence": "Requires >=2 independent repository observations and explicit --approved flag.",
    },
    {
        "item_id": "IMP-CORE-GATE-MODIFY",
        "title": "Modify core quality gate or secret scanning enforcement",
        "description": "Change hard-gate logic in quality_gate.py, secret_scan.py, or release.py.",
        "category": "security",
        "risk_tier": "high-risk",
        "target_files": ["scripts/quality_gate.py", "scripts/secret_scan.py", "scripts/release.py"],
        "evidence": "Security-critical core scripts must never be auto-modified.",
    },
]


def _now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _today_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _rollback_ref() -> dict:
    if not is_git_repo(SKILL_ROOT):
        return {"is_git_repo": False, "commit": "unavailable", "tag": "unavailable"}
    head = git(SKILL_ROOT, "rev-parse", "--short", "HEAD")
    tag = git(SKILL_ROOT, "describe", "--tags", "--always")
    return {
        "is_git_repo": True,
        "commit": head.stdout.strip() if head.ok else "unknown",
        "tag": tag.stdout.strip() if tag.ok else "none",
    }


def _validate_level2_files() -> dict:
    checks = [
        ("knowledge-base.json", "knowledge-base.schema.json"),
        ("experiments.json", "experiments.schema.json"),
        ("tool-discoveries.json", "tool-discoveries.schema.json"),
    ]
    results: dict = {}
    all_ok = True
    for data_name, schema_name in checks:
        data_path = LEARNING_DIR / data_name
        schema_path = SCHEMAS_DIR / schema_name
        if not data_path.exists():
            results[data_name] = {"ok": False, "errors": [f"missing {data_name}"]}
            all_ok = False
            continue
        data = load_json(data_path)
        errs = validate_against_schema(data, schema_path)
        results[data_name] = {"ok": not errs, "errors": errs}
        if errs:
            all_ok = False
    return {"all_valid": all_ok, "files": results}


def _run_selftest() -> dict:
    if not SELFTEST_PATH.exists():
        return {"ok": False, "code": 2, "summary": f"missing {SELFTEST_PATH}"}
    res = run([sys.executable, "-B", str(SELFTEST_PATH)], cwd=SKILL_ROOT, timeout=300)
    return {
        "ok": res.ok,
        "code": res.code,
        "seconds": round(res.seconds, 2),
        "tail": res.tail(15),
    }


def cmd_analyze(args) -> int:
    validation = _validate_level2_files()
    patterns = load_json(LEARNING_DIR / "patterns.json")
    exps = load_json(LEARNING_DIR / "experiments.json")
    scripts = sorted(p.name for p in (SKILL_ROOT / "scripts").glob("*.py") if not p.name.startswith("_"))

    emit({
        "status": "analyzed",
        "skill_root": str(SKILL_ROOT),
        "rollback_ref": _rollback_ref(),
        "level2_validation": validation,
        "counts": {
            "scripts": len(scripts),
            "patterns": len(patterns.get("patterns", [])),
            "experiments": len(exps.get("experiments", [])),
            "schemas": len(list(SCHEMAS_DIR.glob("*.schema.json"))),
        },
        "selftest_present": SELFTEST_PATH.exists(),
    }, out_path=args.out)
    return 0


def cmd_propose(args) -> int:
    proposals = list(BUILTIN_PROPOSALS)
    if args.project:
        project_root = resolve_project_path(args.project)
        backlog_path = project_root / ".gitsy" / "learning" / "improvement-backlog.json"
        if backlog_path.exists():
            backlog = load_json(backlog_path)
            for item in backlog.get("items", []):
                proposals.append({
                    "item_id": item.get("item_id"),
                    "title": item.get("title"),
                    "description": item.get("description"),
                    "category": item.get("category"),
                    "risk_tier": "medium-risk",
                    "target_files": item.get("target_files", []),
                    "evidence": f"From project backlog ({backlog_path.name})",
                })

    emit({
        "status": "proposed",
        "policy": {
            "low-risk": "auto-apply allowed after tests/selftest.py passes",
            "medium-risk": "requires --approved and tests/selftest.py pass",
            "high-risk": "never auto-applied",
        },
        "count": len(proposals),
        "proposals": proposals,
    }, out_path=args.out)
    return 0


def cmd_apply(args) -> int:
    item_id = args.item_id
    proposals_by_id = {p["item_id"]: p for p in BUILTIN_PROPOSALS}
    item = proposals_by_id.get(item_id)
    if not item:
        die(f"Unknown improvement item_id '{item_id}'. Run `propose` to list available items.")

    risk = item["risk_tier"]
    if risk == "high-risk":
        die(f"Refused: '{item_id}' is high-risk and is NEVER auto-applied.", code=1)
    if risk == "medium-risk" and not args.approved:
        die(f"Blocked: '{item_id}' is medium-risk and requires --approved.", code=1)

    validation = _validate_level2_files()
    if not validation["all_valid"]:
        die(f"Aborted: Level 2 schema validation failed: {validation}")

    selftest = _run_selftest()
    if not selftest["ok"]:
        die(f"Aborted: tests/selftest.py failed (exit {selftest['code']}): {selftest['tail']}", code=1)

    rollback = _rollback_ref()
    existing_log = IMPROVEMENT_LOG.read_text(encoding="utf-8") if IMPROVEMENT_LOG.exists() else "# Gitsy Skill Improvement Log\n\n"
    entry = (
        f"\n## {item_id} ({_today_iso()})\n\n"
        f"- **Timestamp**: {_now_iso()}\n"
        f"- **Title**: {item['title']}\n"
        f"- **Risk Tier**: `{risk}` (approved={bool(args.approved)})\n"
        f"- **Evidence**: {item['evidence']} (selftest.py exit={selftest['code']}, duration={selftest['seconds']}s)\n"
        f"- **Rollback Reference**: commit=`{rollback['commit']}`, tag=`{rollback['tag']}`\n"
    )
    IMPROVEMENT_LOG.write_text(existing_log.rstrip() + "\n" + entry, encoding="utf-8")

    emit({
        "status": "applied",
        "item": item,
        "selftest": selftest,
        "rollback_ref": rollback,
        "improvement_log": str(IMPROVEMENT_LOG),
    }, out_path=args.out)
    return 0


def build_parser():
    p = parser(description="Gitsy Self-Modification & Continuous Skill Improvement")
    sub = p.add_subparsers(dest="command", required=True)

    p_an = sub.add_parser("analyze", help="Analyze Level 2 learning health and schema validity")
    p_an.add_argument("--out", default=None)

    p_prop = sub.add_parser("propose", help="List risk-tiered improvement proposals")
    p_prop.add_argument("--project", default=None, help="Optional project path to include Level 1 backlog")
    p_prop.add_argument("--out", default=None)

    p_apply = sub.add_parser("apply", help="Apply an improvement item after selftest verification")
    p_apply.add_argument("--item-id", required=True, help="Improvement item ID from `propose`")
    p_apply.add_argument("--approved", action="store_true", help="Explicitly approve medium-risk item")
    p_apply.add_argument("--out", default=None)

    return p


def main() -> int:
    args = build_parser().parse_args()
    handlers = {
        "analyze": cmd_analyze,
        "propose": cmd_propose,
        "apply": cmd_apply,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
