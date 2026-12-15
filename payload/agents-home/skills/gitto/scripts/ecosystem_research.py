#!/usr/bin/env python3
"""gitsy ecosystem_research.py - Open-Source Ecosystem Research Engine.

Reads the curated Level 2 catalogue (learning/tool-discoveries.json), checks
which vetted OSS tools are installed locally without executing external code,
and recommends compatible integrations for a target project.

Subcommands:
  catalogue   List all vetted OSS tools from learning/tool-discoveries.json
  probe       Check which vetted OSS tools are installed locally (via PATH lookup)
  recommend   Recommend compatible OSS integrations for a target project
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
from pathlib import Path

from gitsy_common import (
    die,
    emit,
    is_git_repo,
    load_json,
    parser,
    resolve_project_path,
    validate_against_schema,
    which,
)

SKILL_ROOT = Path(__file__).resolve().parent.parent
DISCOVERIES_PATH = SKILL_ROOT / "learning" / "tool-discoveries.json"
DISCOVERIES_SCHEMA = SKILL_ROOT / "learning" / "schemas" / "tool-discoveries.schema.json"

VETTED_TOOL_IDS = (
    "gitleaks",
    "trufflehog",
    "osv-scanner",
    "ruff",
    "actionlint",
    "lychee",
    "vhs",
    "playwright",
    "syft",
    "markdownlint-cli2",
)


def _load_catalogue() -> dict:
    if not DISCOVERIES_PATH.exists():
        die(f"Missing tool-discoveries.json at {DISCOVERIES_PATH}")
    data = load_json(DISCOVERIES_PATH)
    errs = validate_against_schema(data, DISCOVERIES_SCHEMA)
    if errs:
        die(f"Invalid tool-discoveries.json: {errs}")
    return data


def _probe_tools(tools: list[dict]) -> list[dict]:
    results: list[dict] = []
    for tool in tools:
        tid = tool.get("id", "")
        if tid not in VETTED_TOOL_IDS:
            continue
        binary_path = which(tid)
        results.append({
            "id": tid,
            "name": tool.get("name"),
            "category": tool.get("category"),
            "installed": bool(binary_path),
            "binary_path": binary_path,
            "integration_status": tool.get("integration_status"),
            "license": tool.get("license"),
        })
    return results


def _project_signals(project_root: Path) -> dict:
    has_python = any(
        (project_root / f).exists()
        for f in ("pyproject.toml", "setup.py", "requirements.txt")
    ) or any(project_root.glob("*.py"))
    has_workflows = (project_root / ".github" / "workflows").is_dir()
    has_lockfiles = any(
        (project_root / f).exists()
        for f in ("package-lock.json", "yarn.lock", "pnpm-lock.yaml", "Cargo.lock", "poetry.lock", "uv.lock")
    )
    has_markdown = any(project_root.glob("*.md"))
    has_node_web = (project_root / "package.json").exists()
    has_cli_markers = (project_root / "pyproject.toml").exists() or (project_root / "Cargo.toml").exists()

    return {
        "is_git_repo": is_git_repo(project_root),
        "has_python": has_python,
        "has_workflows": has_workflows,
        "has_lockfiles": has_lockfiles,
        "has_markdown": has_markdown,
        "has_node_web": has_node_web,
        "has_cli_markers": has_cli_markers,
    }


def cmd_catalogue(args) -> int:
    data = _load_catalogue()
    tools = data.get("tools", [])
    if args.category:
        tools = [t for t in tools if t.get("category") == args.category]
    emit({
        "schema_version": data.get("schema_version"),
        "updated_at": data.get("updated_at"),
        "count": len(tools),
        "tools": tools,
    }, out_path=args.out)
    return 0


def cmd_probe(args) -> int:
    data = _load_catalogue()
    probed = _probe_tools(data.get("tools", []))
    installed_count = sum(1 for item in probed if item["installed"])
    emit({
        "execution_policy": "PATH lookup only (no external binaries executed)",
        "vetted_total": len(probed),
        "installed_count": installed_count,
        "tools": probed,
    }, out_path=args.out)
    return 0


def cmd_recommend(args) -> int:
    project_root = resolve_project_path(args.project)
    if not project_root.exists():
        die(f"Project path does not exist: {project_root}")

    data = _load_catalogue()
    tools_by_id = {t["id"]: t for t in data.get("tools", []) if "id" in t}
    probed = {item["id"]: item for item in _probe_tools(data.get("tools", []))}
    signals = _project_signals(project_root)

    recommendations: list[dict] = []

    def add_rec(tool_id: str, fit_reason: str):
        tool = tools_by_id.get(tool_id)
        if not tool:
            return
        probe_info = probed.get(tool_id, {})
        recommendations.append({
            "id": tool_id,
            "name": tool.get("name"),
            "category": tool.get("category"),
            "installed_locally": probe_info.get("installed", False),
            "integration_status": tool.get("integration_status"),
            "fit_reason": fit_reason,
            "security_notes": tool.get("security_notes"),
            "official_repo": tool.get("official_repo"),
        })

    if signals["is_git_repo"]:
        add_rec("gitleaks", "Git repository detected; complements stdlib secret_scan.py.")
    if signals["has_python"]:
        add_rec("ruff", "Python project detected; fast offline AST linting and formatting.")
    if signals["has_workflows"]:
        add_rec("actionlint", ".github/workflows/ detected; validates Actions YAML and expression safety.")
    if signals["has_lockfiles"]:
        add_rec("osv-scanner", "Dependency lockfiles detected; checks known vulnerabilities via OSV.")
    if signals["has_markdown"]:
        add_rec("lychee", "Markdown documentation detected; verifies external and local links.")
    if signals["has_cli_markers"]:
        add_rec("vhs", "CLI/dev-tool markers detected; enables reproducible terminal recordings.")
    if signals["has_node_web"]:
        add_rec("playwright", "Web/Node project detected; enables deterministic browser screenshots.")

    emit({
        "project": str(project_root),
        "signals": signals,
        "recommendations_count": len(recommendations),
        "recommendations": recommendations,
    }, out_path=args.out)
    return 0


def build_parser():
    p = parser(description="Gitsy Open-Source Ecosystem Research Engine")
    sub = p.add_subparsers(dest="command", required=True)

    p_cat = sub.add_parser("catalogue", help="List vetted OSS tools from tool-discoveries.json")
    p_cat.add_argument("--category", default=None, help="Filter by tool category")
    p_cat.add_argument("--out", default=None)

    p_probe = sub.add_parser("probe", help="Check which vetted OSS tools are installed locally")
    p_probe.add_argument("--out", default=None)

    p_rec = sub.add_parser("recommend", help="Recommend compatible OSS tools for a project")
    p_rec.add_argument("--project", required=True, help="Project path or name")
    p_rec.add_argument("--out", default=None)

    return p


def main() -> int:
    args = build_parser().parse_args()
    handlers = {
        "catalogue": cmd_catalogue,
        "probe": cmd_probe,
        "recommend": cmd_recommend,
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
