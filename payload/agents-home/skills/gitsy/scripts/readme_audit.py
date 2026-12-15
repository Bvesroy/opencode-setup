#!/usr/bin/env python3
"""gitsy readme_audit.py - README Discovery & Conversion Analyzer.

Evaluates README.md against the project-type strategy in
learning/knowledge-base.json, cross-checking CLI entrypoints and commands
against the actual repository, flagging AI cliches, unverified superlatives,
fake badges, and outputting a 0-100 score, PASS/WARN/FAIL status, and
concrete evidence-backed fixes.

Usage:
  python3 scripts/run.py readme_audit.py --project . [--out readme_audit.json]
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import re
import sys
from pathlib import Path

from discoverability import (
    classify_project_category,
    extract_source_signals,
    load_knowledge_base,
)
from gitsy_common import (
    die,
    emit,
    parser,
    read_text,
    resolve_project_path,
)
from project_scan import scan

AI_CLICHES = (
    "seamless",
    "seamlessly",
    "revolutionary",
    "delve",
    "game-changer",
    "game changer",
    "cutting-edge",
    "unlock the power",
    "elevate your",
    "effortlessly",
    "supercharge",
    "harness the power",
    "streamline your",
    "next-generation",
    "state-of-the-art",
)

UNVERIFIED_SUPERLATIVES = (
    "100% secure",
    "zero bugs",
    "bug-free",
    "blazingly fast",
    "best-in-class",
    "industry-leading",
    "never fails",
    "infinite scale",
)

PLACEHOLDER_PATTERNS = (
    r"your[-_](?:org|username|user|repo|project)",
    r"<(?:your[-_]|owner|repo|token|api[-_]?key)>",
    r"https?://example\.com",
)


def _find_readme(root: Path) -> Path | None:
    for name in ("README.md", "readme.md", "README.rst", "README.txt", "README"):
        candidate = root / name
        if candidate.is_file():
            return candidate
    return None


def _extract_headings(text: str) -> list[tuple[int, int, str]]:
    headings: list[tuple[int, int, str]] = []
    in_fence = False
    for idx, line in enumerate(text.splitlines(), start=1):
        stripped = line.strip()
        if stripped.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        m = re.match(r"^(#{1,6})\s+(.+?)\s*#*$", stripped)
        if m:
            headings.append((idx, len(m.group(1)), m.group(2).strip()))
    return headings


def _has_section(headings: list[tuple[int, int, str]], *keywords: str) -> bool:
    for _, _, title in headings:
        lower = title.lower()
        if any(kw in lower for kw in keywords):
            return True
    return False


def audit_readme(root: Path, category_override: str = "") -> dict:
    """Audit repository README against knowledge-base strategy and repo evidence."""
    scan_data = scan(root)
    source_signals = extract_source_signals(root, scan_data)
    detected_cat, _ = classify_project_category(scan_data, source_signals)
    category = category_override or detected_cat

    kb = load_knowledge_base()
    strategy = (kb.get("project_types") or {}).get(category, {})

    readme_path = _find_readme(root)
    if not readme_path:
        return {
            "project_root": str(root),
            "readme_path": "",
            "project_category": category,
            "score": 0,
            "status": "FAIL",
            "checks": {},
            "anti_patterns_found": [],
            "fixes": [
                {
                    "severity": "blocker",
                    "area": "readme",
                    "evidence": "No README.md found at repository root",
                    "fix": f"Create README.md following '{category}' strategy: "
                           + ", ".join(strategy.get("required_sections", ["Installation", "Quick Start", "License"])),
                }
            ],
            "knowledge_base_strategy": strategy,
        }

    text = read_text(readme_path, limit=200000)
    lines = text.splitlines()
    lower_text = text.lower()
    headings = _extract_headings(text)
    code_blocks = re.findall(r"```[\s\S]*?```", text)

    checks: dict[str, dict] = {}
    fixes: list[dict] = []
    score = 0

    # 1. Opening clarity (12 pts)
    has_h1 = any(lvl == 1 for _, lvl, _ in headings)
    intro_lines = []
    for line in lines[:25]:
        s = line.strip()
        if s and not s.startswith(("#", "!", "[!", "<img", "<div", "</div", "---")):
            intro_lines.append(s)
    opening_ok = has_h1 and bool(intro_lines) and len(" ".join(intro_lines)) >= 25
    checks["opening_clarity"] = {
        "passed": opening_ok,
        "points": 12 if opening_ok else (5 if has_h1 else 0),
        "max_points": 12,
        "detail": "H1 title and concise opening summary present" if opening_ok else "Missing H1 title or clear opening summary in top 25 lines",
    }
    score += checks["opening_clarity"]["points"]
    if not opening_ok:
        fixes.append({
            "severity": "high",
            "area": "opening_clarity",
            "evidence": f"{readme_path.name}:1",
            "fix": "Add an H1 title followed by a 1-2 sentence plain-language summary of what the project does.",
        })

    # 2. Problem statement (10 pts)
    problem_ok = _has_section(headings, "why", "problem", "overview", "about", "motivation", "capabilities") or bool(
        re.search(r"\b(solves?|designed to|built to|helps?\s+\w+\s+to|without\s+needing)\b", lower_text[:1500])
    )
    checks["problem_statement"] = {
        "passed": problem_ok,
        "points": 10 if problem_ok else 0,
        "max_points": 10,
        "detail": "Problem/purpose statement detected" if problem_ok else "No clear problem statement or motivation found",
    }
    score += checks["problem_statement"]["points"]
    if not problem_ok:
        fixes.append({
            "severity": "medium",
            "area": "problem_statement",
            "evidence": readme_path.name,
            "fix": "State the concrete problem this project solves and who it is for near the top.",
        })

    # 3. Installation (12 pts)
    install_ok = _has_section(headings, "install", "setup", "getting started", "environment") or bool(
        re.search(r"\b(pip install|uv |npm install|pnpm add|yarn add|cargo install|go install|brew install|git clone)\b", lower_text)
    )
    checks["installation"] = {
        "passed": install_ok,
        "points": 12 if install_ok else 0,
        "max_points": 12,
        "detail": "Installation instructions present" if install_ok else "No installation or setup instructions detected",
    }
    score += checks["installation"]["points"]
    if not install_ok:
        pm = scan_data.get("package_manager") or "your package manager"
        fixes.append({
            "severity": "high",
            "area": "installation",
            "evidence": readme_path.name,
            "fix": f"Add an Installation section with verified commands for {pm}.",
        })

    # 4. Quick-start (12 pts)
    quickstart_ok = (_has_section(headings, "quick start", "quickstart", "usage", "example", "reproduc") and len(code_blocks) >= 1) or len(code_blocks) >= 2
    checks["quick_start"] = {
        "passed": quickstart_ok,
        "points": 12 if quickstart_ok else (4 if code_blocks else 0),
        "max_points": 12,
        "detail": f"Quick-start/usage section with {len(code_blocks)} code block(s)" if quickstart_ok else "Missing dedicated Quick Start / Usage section with runnable code block",
    }
    score += checks["quick_start"]["points"]
    if not quickstart_ok:
        fixes.append({
            "severity": "high",
            "area": "quick_start",
            "evidence": readme_path.name,
            "fix": "Add a Quick Start section with a minimal, copy-pasteable code or CLI example.",
        })

    # 5. Verified commands cross-check (12 pts)
    repo_cmds = source_signals.get("cli_commands", [])
    matched_cmds = [c for c in repo_cmds if c.lower() in lower_text]
    pkg_scripts = []
    if (root / "package.json").exists():
        import json
        try:
            pkg = json.loads(read_text(root / "package.json", limit=40000) or "{}")
            pkg_scripts = list((pkg.get("scripts") or {}).keys())
        except Exception:
            pkg_scripts = []
    matched_scripts = [s for s in pkg_scripts if s.lower() in lower_text]

    if repo_cmds or pkg_scripts:
        cmds_ok = bool(matched_cmds or matched_scripts)
        cmd_detail = (
            f"Verified repo commands/scripts referenced in README: {', '.join((matched_cmds + matched_scripts)[:6])}"
            if cmds_ok
            else "Repository defines CLI commands/scripts that are not mentioned in README"
        )
    else:
        cmds_ok = len(code_blocks) >= 1
        cmd_detail = "No CLI scripts in manifests; code examples present" if cmds_ok else "No verifiable commands or code examples found"

    checks["verified_commands"] = {
        "passed": cmds_ok,
        "points": 12 if cmds_ok else 0,
        "max_points": 12,
        "detail": cmd_detail,
    }
    score += checks["verified_commands"]["points"]
    if not cmds_ok:
        sample = ", ".join((repo_cmds or pkg_scripts)[:5])
        fixes.append({
            "severity": "high",
            "area": "verified_commands",
            "evidence": f"Repo commands: {sample}" if sample else readme_path.name,
            "fix": f"Document actual verified commands/entrypoints from the repository ({sample or 'see entry_points'}).",
        })

    # 6. Configuration (8 pts)
    config_ok = _has_section(headings, "config", "flag", "option", "environment", "auth", "input", "parameter") or bool(
        re.search(r"(--[a-z0-9-]+|\.env|environment variable)", lower_text)
    )
    checks["configuration"] = {
        "passed": config_ok,
        "points": 8 if config_ok else 0,
        "max_points": 8,
        "detail": "Configuration / flags / environment documentation found" if config_ok else "No configuration, flags, or environment variable documentation found",
    }
    score += checks["configuration"]["points"]
    if not config_ok:
        fixes.append({
            "severity": "medium",
            "area": "configuration",
            "evidence": readme_path.name,
            "fix": "Add a Configuration / Options section documenting flags, env vars, or config keys.",
        })

    # 7. Limitations (8 pts)
    limits_ok = _has_section(headings, "limitation", "caveat", "known issue", "scope", "troubleshooting", "safety") or bool(
        re.search(r"\b(limitation|caveat|not supported|does not support|known issue)\b", lower_text)
    )
    checks["limitations"] = {
        "passed": limits_ok,
        "points": 8 if limits_ok else 0,
        "max_points": 8,
        "detail": "Honest limitations or scope caveats documented" if limits_ok else "No Limitations or Known Issues section found",
    }
    score += checks["limitations"]["points"]
    if not limits_ok:
        fixes.append({
            "severity": "medium",
            "area": "limitations",
            "evidence": readme_path.name,
            "fix": "Add a concise Limitations section stating OS/runtime constraints or unsupported cases.",
        })

    # 8. License (8 pts)
    has_license_file = any((root / n).exists() for n in ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING"))
    license_in_readme = _has_section(headings, "license") or "license" in lower_text
    license_ok = has_license_file and license_in_readme
    checks["license"] = {
        "passed": license_ok,
        "points": 8 if license_ok else (4 if license_in_readme or has_license_file else 0),
        "max_points": 8,
        "detail": "LICENSE file exists and is referenced in README" if license_ok else "Missing LICENSE file or License section in README",
    }
    score += checks["license"]["points"]
    if not license_ok:
        fixes.append({
            "severity": "medium",
            "area": "license",
            "evidence": readme_path.name,
            "fix": "Ensure a LICENSE file exists at repo root and add a License section to README.",
        })

    # 9. Visual hierarchy (8 pts)
    h2_count = sum(1 for _, lvl, _ in headings if lvl == 2)
    hierarchy_ok = has_h1 and h2_count >= 2 and len(code_blocks) >= 1
    checks["visual_hierarchy"] = {
        "passed": hierarchy_ok,
        "points": 8 if hierarchy_ok else (4 if h2_count >= 1 else 0),
        "max_points": 8,
        "detail": f"H1 present, {h2_count} H2 sections, {len(code_blocks)} code block(s)" if hierarchy_ok else "Weak visual hierarchy (needs H1, >=2 H2 sections, and code blocks)",
    }
    score += checks["visual_hierarchy"]["points"]
    if not hierarchy_ok:
        fixes.append({
            "severity": "low",
            "area": "visual_hierarchy",
            "evidence": readme_path.name,
            "fix": "Organize README with clear H2 sections, fenced code blocks, and scannable lists.",
        })

    # 10 & 11. Anti-patterns & owner voice consistency (10 pts)
    anti_patterns_found: list[dict] = []
    for idx, line in enumerate(lines, start=1):
        l_lower = line.lower()
        for phrase in AI_CLICHES:
            if re.search(rf"\b{re.escape(phrase)}\b", l_lower):
                anti_patterns_found.append({
                    "kind": "ai_cliche",
                    "phrase": phrase,
                    "line": idx,
                    "snippet": line.strip()[:120],
                })
        for phrase in UNVERIFIED_SUPERLATIVES:
            if phrase in l_lower:
                anti_patterns_found.append({
                    "kind": "unverified_superlative",
                    "phrase": phrase,
                    "line": idx,
                    "snippet": line.strip()[:120],
                })
        for pat in PLACEHOLDER_PATTERNS:
            m = re.search(pat, l_lower)
            if m:
                anti_patterns_found.append({
                    "kind": "placeholder_or_fake_badge",
                    "phrase": m.group(0),
                    "line": idx,
                    "snippet": line.strip()[:120],
                })

    # Check for badges pointing to missing GitHub workflow files
    for idx, line in enumerate(lines, start=1):
        for wf_match in re.finditer(r"actions/workflows/([A-Za-z0-9_.-]+\.ya?ml)", line):
            wf_name = wf_match.group(1)
            if not (root / ".github" / "workflows" / wf_name).exists():
                anti_patterns_found.append({
                    "kind": "fake_badge",
                    "phrase": wf_name,
                    "line": idx,
                    "snippet": line.strip()[:120],
                })

    voice_ok = len(anti_patterns_found) == 0
    penalty = min(10, len(anti_patterns_found) * 3)
    voice_points = max(0, 10 - penalty)
    checks["owner_voice_and_anti_patterns"] = {
        "passed": voice_ok,
        "points": voice_points,
        "max_points": 10,
        "detail": "Clean technical voice with zero AI cliches or fake badges" if voice_ok else f"Found {len(anti_patterns_found)} AI cliche / superlative / placeholder issue(s)",
    }
    score += voice_points
    for ap_item in anti_patterns_found[:8]:
        fixes.append({
            "severity": "medium" if ap_item["kind"] != "fake_badge" else "high",
            "area": ap_item["kind"],
            "evidence": f"{readme_path.name}:{ap_item['line']} ({ap_item['phrase']})",
            "fix": f"Replace '{ap_item['phrase']}' with concrete, verifiable technical language or remove broken badge.",
        })

    score = max(0, min(100, score))
    status = "PASS" if score >= 80 else ("WARN" if score >= 50 else "FAIL")

    return {
        "project_root": str(root),
        "readme_path": str(readme_path.relative_to(root)),
        "project_category": category,
        "score": score,
        "status": status,
        "checks": checks,
        "anti_patterns_found": anti_patterns_found,
        "fixes": fixes,
        "knowledge_base_strategy": strategy,
    }


def main(argv=None) -> int:
    ap = parser(description="gitsy README Discovery & Conversion Analyzer")
    ap.add_argument("--project", default=None, help="Path or name of the project directory")
    ap.add_argument("--category", default="", help="Optional project category override")
    ap.add_argument("--out", default="", help="Write JSON output to this path as well as stdout")
    args = ap.parse_args(argv)

    root = resolve_project_path(args.project)
    if not root.is_dir():
        die(f"project directory not found: {root}")

    report = audit_readme(root, category_override=args.category)
    emit(report, args.out or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
