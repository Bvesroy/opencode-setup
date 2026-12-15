#!/usr/bin/env python3
"""gitsy / gitto publishing_plan.py - Intelligent Publishing Strategy, Community & Promotion Engine.

Evaluates project readiness and produces a structured publishing plan:
  - fixes required before publishing
  - include / exclude & gitignore recommendations
  - documentation & visual asset recommendations
  - CI/CD & release appropriateness
  - GitHub metadata configuration (description, topics, license, visibility)
  - community health files (CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, templates)
  - explicit authorization gates (remote creation, push, release, promotion)
  - optional grounded, non-clickbait promotional drafts (--draft-promo) with auto_post=false

Usage:
  python3 scripts/run.py publishing_plan.py --project ~/Developer/MyProject [--out plan.json] [--draft-promo]
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import json
import re
import sys
from pathlib import Path

from gitsy_common import (
    GITTO_VERSION,
    die,
    emit,
    is_git_repo,
    parser,
    read_text,
    resolve_project_path,
)


def _extract_readme_summary(root: Path) -> str:
    for name in ("README.md", "README.rst", "README.txt", "README"):
        p = root / name
        if p.is_file():
            for line in read_text(p).splitlines():
                s = line.strip()
                if not s or s.startswith(("#", "!", "[", "<", "---", "```")):
                    continue
                return s[:220]
    return ""


def _language_names(scan_info: dict) -> list[str]:
    names = []
    for item in scan_info.get("languages") or []:
        if isinstance(item, str) and item.strip():
            names.append(item.strip())
        elif isinstance(item, dict):
            val = item.get("name") or item.get("language") or ""
            if val:
                names.append(str(val).strip())
    return names


def _build_promotional_drafts(scan_info: dict, gate_report: dict, meta: dict) -> dict:
    name = meta.get("name") or scan_info.get("name") or "project"
    app_type = scan_info.get("app_type") or "library"
    langs = _language_names(scan_info)
    lang_str = ", ".join(langs[:3]) if langs else "cross-platform"
    desc = meta.get("description") or f"{name} ({app_type}, {lang_str})."
    cmds = scan_info.get("commands") or {}
    install_cmd = cmds.get("install") or ""
    test_cmd = cmds.get("test") or ""
    lic = meta.get("license") or "open source"
    ver = scan_info.get("version") or "0.1.0"

    install_line = f"Install: `{install_cmd}`" if install_cmd else "See README for setup instructions."
    test_line = f"Verified locally with `{test_cmd}`." if test_cmd else "Includes local verification checks."

    return {
        "auto_post": False,
        "requires_authorization": True,
        "grounded_facts": {
            "name": name,
            "app_type": app_type,
            "languages": langs[:5],
            "version": ver,
            "license": lic,
            "quality_gate_verdict": gate_report.get("verdict"),
        },
        "short_announcement": (
            f"{name} ({ver}) — {desc} Built with {lang_str} and licensed under {lic}. "
            f"{install_line}"
        ).strip(),
        "technical_launch_post": (
            f"## {name}\n\n"
            f"{desc}\n\n"
            f"- **Type**: {app_type}\n"
            f"- **Stack**: {lang_str}\n"
            f"- **License**: {lic}\n\n"
            f"### Getting Started\n\n"
            f"{install_line}\n\n"
            f"### Verification\n\n"
            f"{test_line}\n"
        ),
        "release_announcement": (
            f"### {name} v{ver}\n\n"
            f"This release packages {name} ({lang_str}) with documented setup and "
            f"local verification ({test_line}). Checksums are published alongside release artifacts."
        ),
        "showcase": (
            f"{name} is a {app_type} written in {lang_str}. "
            f"It focuses on clear setup, reproducible local checks, and transparent documentation "
            f"without unverified claims."
        ),
        "demo_script": [
            f"1. Clone or inspect {name} and check the README.",
            f"2. Run setup: {install_cmd or 'follow README install steps'}.",
            f"3. Run verification: {test_cmd or 'run project smoke/help command'}.",
            "4. Review the output and generated artifacts.",
        ],
        "social_preview_description": desc[:160],
    }


def build_plan(root: Path, draft_promo: bool = False) -> dict:
    from project_scan import scan as scan_project
    from quality_gate import run_gate
    from ci_plan import plan as plan_ci
    from ignorefix import detect_stacks
    from license import inspect as inspect_license

    scan_info = scan_project(root, deep=False)
    gate_report = run_gate(root, require_remote=False, require_license=False)
    ci_info = plan_ci(root)
    lic_info = inspect_license(root)
    stacks = detect_stacks(root)

    gate_map = {g["id"]: g for g in gate_report["gates"]}
    app_type = scan_info.get("app_type") or "library"
    name = scan_info.get("name") or root.name
    git_ok = is_git_repo(root)

    # 1. What to fix
    fixes_required = []
    for g in gate_report["gates"]:
        if g["status"] == "FAIL":
            fixes_required.append({
                "gate": g["id"],
                "severity": "critical" if g["critical"] else "normal",
                "issue": f"{g['name']}: {g['detail']}",
                "evidence": g["evidence"][:5],
            })
        elif g["status"] == "WARN":
            fixes_required.append({
                "gate": g["id"],
                "severity": "recommended",
                "issue": f"{g['name']}: {g['detail']}",
                "evidence": g["evidence"][:3],
            })

    # 2. Include / exclude
    exclude_patterns = [".env", ".env.*", ".gitsy/", ".DS_Store", "*.log"]
    if "python" in stacks:
        exclude_patterns.extend(["__pycache__/", ".venv/", ".pytest_cache/", "dist/", "*.egg-info/"])
    if "node" in stacks:
        exclude_patterns.extend(["node_modules/", ".next/", "dist/", "coverage/"])
    if "rust" in stacks:
        exclude_patterns.extend(["target/"])
    if "swift" in stacks:
        exclude_patterns.extend([".build/", "DerivedData/"])

    include_items = [
        p for p in ("README.md", "LICENSE", "CONTRIBUTING.md", "SECURITY.md", "src", "scripts", "tests", "docs")
        if (root / p).exists()
    ]
    include_exclude = {
        "include": include_items,
        "exclude_gitignore": sorted(set(exclude_patterns)),
        "detected_stacks": stacks,
        "has_gitignore": (root / ".gitignore").is_file(),
    }

    # 3. Docs needed
    docs_needed = []
    if gate_map["G2"]["status"] != "PASS":
        docs_needed.append({"file": "README.md", "reason": gate_map["G2"]["detail"], "priority": "high"})
    if not (root / "CHANGELOG.md").exists() and scan_info.get("version"):
        docs_needed.append({"file": "CHANGELOG.md", "reason": "Track versioned changes cleanly.", "priority": "medium"})
    if app_type in ("api-sdk", "library", "cli") and not (root / "docs").is_dir():
        docs_needed.append({"file": "docs/", "reason": f"Recommended reference docs for {app_type}.", "priority": "low"})

    # 4. Visuals needed
    visuals_needed = []
    if app_type in ("web-app", "desktop-app"):
        visuals_needed.append({"type": "screenshot", "reason": "Real UI screenshot grounded in running app."})
    elif app_type == "cli":
        visuals_needed.append({"type": "terminal-demo", "reason": "Real terminal capture (e.g., VHS/SVG) of --help and sample run."})
    else:
        visuals_needed.append({"type": "architecture-diagram", "reason": "Concise SVG/Mermaid architecture overview."})

    # 5. CI / release appropriateness
    has_workflows = (root / ".github" / "workflows").is_dir() and any((root / ".github" / "workflows").glob("*.y*ml"))
    ci_release = {
        "ci_appropriate": bool(scan_info.get("commands", {}).get("test") or stacks),
        "has_workflows": has_workflows,
        "recommended_workflows": [w["file"] for w in ci_info.get("workflows", [])] if isinstance(ci_info, dict) else [],
        "release_appropriate": app_type in ("cli", "desktop-app", "library", "dev-tool", "api-sdk"),
        "checksums_present": gate_map["G15"]["status"] == "PASS",
    }

    # 6. Metadata config
    readme_summary = _extract_readme_summary(root)
    langs = [l.lower() for l in _language_names(scan_info)]
    topics = sorted(set([app_type] + langs[:4]))[:6]
    metadata_config = {
        "name": name,
        "description": readme_summary or f"{name} ({app_type})",
        "topics": topics,
        "license": lic_info.get("detected_spdx") or lic_info.get("declared_in_manifest") or "MIT",
        "recommended_visibility": "public" if gate_report["verdict"] == "PASS" else "private-until-gates-pass",
    }

    # 7. Community health files
    community_files = {
        "CONTRIBUTING.md": (root / "CONTRIBUTING.md").is_file() or (root / ".github" / "CONTRIBUTING.md").is_file(),
        "CODE_OF_CONDUCT.md": (root / "CODE_OF_CONDUCT.md").is_file() or (root / ".github" / "CODE_OF_CONDUCT.md").is_file(),
        "SECURITY.md": (root / "SECURITY.md").is_file() or (root / ".github" / "SECURITY.md").is_file(),
        "ISSUE_TEMPLATE": (root / ".github" / "ISSUE_TEMPLATE").is_dir(),
        "PULL_REQUEST_TEMPLATE.md": (
            (root / ".github" / "PULL_REQUEST_TEMPLATE.md").is_file()
            or (root / ".github" / "pull_request_template.md").is_file()
        ),
    }
    community_health = {
        "present": [k for k, v in community_files.items() if v],
        "missing": [k for k, v in community_files.items() if not v],
        "gate_status": gate_map["G13"]["status"],
    }

    # 8. Explicit authorization gates
    authorization_gates = [
        {"action": "git_push", "requires_authorization": True, "description": "Push local commits/branches to remote."},
        {"action": "github_repo_create_or_visibility", "requires_authorization": True, "description": "Create GitHub repo or change visibility."},
        {"action": "github_release_publish", "requires_authorization": True, "description": "Create git tag and publish GitHub release."},
        {"action": "promotional_posting", "requires_authorization": True, "auto_post": False, "description": "Never auto-post; user reviews and posts manually."},
    ]

    result = {
        "gitto_version": GITTO_VERSION,
        "project": str(root),
        "project_name": name,
        "app_type": app_type,
        "is_git_repo": git_ok,
        "readiness": {
            "verdict": gate_report["verdict"],
            "summary": gate_report["summary"],
            "required_passes": gate_report["required_passes"],
        },
        "fixes_required": fixes_required,
        "include_exclude": include_exclude,
        "docs_needed": docs_needed,
        "visuals_needed": visuals_needed,
        "ci_release": ci_release,
        "metadata_config": metadata_config,
        "community_health": community_health,
        "authorization_gates": authorization_gates,
    }

    if draft_promo:
        result["promotional_drafts"] = _build_promotional_drafts(scan_info, gate_report, metadata_config)

    return result


def main(argv=None) -> int:
    ap = parser(description="gitto intelligent publishing strategy, community & promotion engine")
    ap.add_argument("--project", required=True, help="Project path or name")
    ap.add_argument("--out", default="", help="Write JSON publishing plan to path")
    ap.add_argument("--draft-promo", action="store_true", help="Generate grounded promotional drafts (auto_post=false)")
    args = ap.parse_args(argv)

    root = resolve_project_path(args.project)
    if not root.is_dir():
        die(f"project directory not found: {root}")

    plan = build_plan(root, draft_promo=args.draft_promo)
    emit(plan, args.out or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
