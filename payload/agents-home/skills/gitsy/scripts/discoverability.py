#!/usr/bin/env python3
"""gitsy discoverability.py - GitHub Discoverability Intelligence Engine.

Analyzes repository identity, extracts real technical terminology from source
files, manifests, CLI commands, APIs, and tests (never claiming functionality
solely from an installed dependency), audits GitHub metadata and community
health files, and consults learning/knowledge-base.json for project-type-specific
README strategy.

Usage:
  python3 scripts/run.py discoverability.py --project . [--out discoverability.json]
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import json
import re
import sys
from collections import Counter
from pathlib import Path

from gitsy_common import (
    die,
    emit,
    load_json,
    parser,
    read_text,
    rel,
    resolve_project_path,
    run,
    walk,
    which,
)
from project_scan import scan

KNOWLEDGE_BASE_PATH = (
    Path(__file__).resolve().parent.parent / "learning" / "knowledge-base.json"
)

PROJECT_CATEGORIES = (
    "cli",
    "web-app",
    "desktop-app",
    "ai-agent",
    "ml",
    "robotics",
    "api-sdk",
    "library",
    "infra",
    "research",
    "dev-tool",
)

SOURCE_EXTS = {
    ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx",
    ".go", ".rs", ".swift", ".kt", ".java", ".rb", ".c", ".cpp", ".h", ".hpp",
    ".sh", ".zsh", ".tf", ".hcl",
}

STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "your",
    "have", "will", "not", "are", "was", "were", "can", "use", "using",
    "used", "all", "any", "each", "more", "most", "other", "such", "when",
    "where", "which", "while", "also", "only", "very", "just", "make",
    "true", "false", "none", "null", "self", "return", "import", "export",
    "const", "let", "var", "def", "class", "func", "function", "async",
    "await", "public", "private", "static", "void", "string", "number",
    "bool", "list", "dict", "path", "file", "data", "name", "value",
    "item", "items", "result", "args", "kwargs", "options", "config",
    "test", "tests", "spec", "main", "init", "index", "utils", "helper",
    "helpers", "common", "base", "core", "src", "lib", "app", "project",
}

COMMUNITY_HEALTH_FILES = (
    "CONTRIBUTING.md",
    "CODE_OF_CONDUCT.md",
    "CHANGELOG.md",
    "SUPPORT.md",
    "CITATION.cff",
    ".github/CONTRIBUTING.md",
    ".github/CODE_OF_CONDUCT.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/ISSUE_TEMPLATE",
)


def load_knowledge_base() -> dict:
    """Load learning/knowledge-base.json if present."""
    if KNOWLEDGE_BASE_PATH.exists():
        return load_json(KNOWLEDGE_BASE_PATH)
    return {}


def _sanitize_topic(raw: str) -> str:
    slug = re.sub(r"[^a-z0-9-]+", "-", raw.lower().strip()).strip("-")
    slug = re.sub(r"-{2,}", "-", slug)
    return slug[:50]


def extract_source_signals(root: Path, scan_data: dict) -> dict:
    """Extract real CLI commands, API symbols, tests, and terminology from source."""
    cli_commands: list[str] = []
    api_symbols: list[str] = []
    test_names: list[str] = []
    term_counts: Counter[str] = Counter()
    domain_markers: Counter[str] = Counter()

    # Manifest-defined CLI entrypoints and scripts (verified in repo manifests)
    pkg = load_json(root / "package.json") if (root / "package.json").exists() else {}
    if isinstance(pkg.get("bin"), dict):
        cli_commands.extend(str(k) for k in pkg["bin"].keys())
    elif isinstance(pkg.get("bin"), str) and pkg.get("name"):
        cli_commands.append(str(pkg["name"]))
    if isinstance(pkg.get("scripts"), dict):
        for sname in list(pkg["scripts"].keys())[:20]:
            term_counts[sname.lower()] += 1

    pyproject_text = read_text(root / "pyproject.toml", limit=60000)
    if pyproject_text:
        for m in re.finditer(r'(?m)^([A-Za-z0-9_.-]+)\s*=\s*"[^"]+:[^"]+"', pyproject_text):
            cli_commands.append(m.group(1))

    # Walk source files (bounded to keep runs fast)
    source_files = [
        p for p in walk(root, include_git=False, max_files=50000)
        if p.suffix.lower() in SOURCE_EXTS
    ]

    for path in source_files[:250]:
        rel_path = rel(root, path)
        lowered_rel = rel_path.lower()
        text = read_text(path, limit=40000)
        if not text:
            continue

        is_test = "test" in lowered_rel or "spec" in lowered_rel
        if is_test:
            test_names.append(rel_path)

        # CLI flags & subcommands in source
        for m in re.finditer(r'add_argument\(\s*["\'](--?[A-Za-z0-9][A-Za-z0-9_-]*)["\']', text):
            cli_commands.append(m.group(1))
        for m in re.finditer(r'add_parser\(\s*["\']([A-Za-z0-9][A-Za-z0-9_-]*)["\']', text):
            cli_commands.append(m.group(1))
        for m in re.finditer(r'\.command\(\s*["\']([A-Za-z0-9][A-Za-z0-9_ :-]*)["\']', text):
            cli_commands.append(m.group(1).split()[0])

        # Public API symbols
        if not is_test:
            for m in re.finditer(r'(?m)^(?:def|class)\s+([A-Za-z][A-Za-z0-9_]{2,})', text):
                sym = m.group(1)
                if not sym.startswith("_"):
                    api_symbols.append(sym)
            for m in re.finditer(r'(?m)^export\s+(?:async\s+)?(?:function|class|const)\s+([A-Za-z][A-Za-z0-9_]{2,})', text):
                api_symbols.append(m.group(1))
            for m in re.finditer(r'(?m)^pub\s+(?:async\s+)?(?:fn|struct|enum|trait)\s+([A-Za-z][A-Za-z0-9_]{2,})', text):
                api_symbols.append(m.group(1))
            for m in re.finditer(r'(?m)^func\s+([A-Z][A-Za-z0-9_]{2,})', text):
                api_symbols.append(m.group(1))

        # Domain markers observed directly in source code (not just dependencies)
        lowered_text = text.lower()
        for marker, pattern in (
            ("ai-agent", r"\b(?:tool_call|agent_loop|system_prompt|invoke_subagent|langchain|langgraph|mcp)\b"),
            ("ml", r"\b(?:torch\.nn|dataloader|backprop|model\.eval|checkpoint|tokenizer|embeddings?)\b"),
            ("robotics", r"\b(?:rclpy|rospy|ros2|urdf|gazebo|mujoco|cmd_vel|odometry|tf2)\b"),
            ("infra", r"\b(?:terraform|kubernetes|helm|dockerfile|resource\s+\"aws_|kubectl)\b"),
            ("web-app", r"\b(?:usestate|useeffect|createbrowserrouter|fastapi|express\(|flask\(|next/)\b"),
            ("api-sdk", r"\b(?:httpclient|apiclient|bearer\s+token|rate_limit|pagination|webhook)\b"),
            ("cli", r"\b(?:argparse|click\.command|typer\.typer|commander|clap::parser|cobra\.command)\b"),
            ("dev-tool", r"\b(?:eslint|prettier|webpack|vite\.config|rollup|linter|formatter|ast)\b"),
        ):
            if re.search(pattern, lowered_text):
                domain_markers[marker] += 1

        # Extract meaningful technical identifiers from source/docstrings
        for token in re.findall(r"\b[a-z][a-z0-9_-]{3,28}\b", lowered_text):
            if token not in STOP_WORDS and not token.isdigit():
                term_counts[token] += 1

    # Also inspect tests for function/describe names
    for tpath in test_names[:30]:
        ttext = read_text(root / tpath, limit=20000)
        for m in re.finditer(r'(?m)^(?:def|async def)\s+(test_[A-Za-z0-9_]+)', ttext):
            if len(test_names) < 40:
                test_names.append(f"{tpath}::{m.group(1)}")

    # Separate manifest dependencies (never used alone to claim functionality)
    manifest_deps: list[str] = []
    for key in ("dependencies", "devDependencies", "peerDependencies"):
        if isinstance(pkg.get(key), dict):
            manifest_deps.extend(sorted(pkg[key].keys()))

    return {
        "cli_commands": sorted(dict.fromkeys(cli_commands))[:40],
        "api_symbols": sorted(dict.fromkeys(api_symbols))[:50],
        "test_names": test_names[:40],
        "domain_markers": dict(domain_markers),
        "verified_terms": [term for term, _ in term_counts.most_common(35)],
        "manifest_dependencies": sorted(set(manifest_deps))[:40],
    }


def classify_project_category(scan_data: dict, source_signals: dict) -> tuple[str, list[str]]:
    """Map project scan + source signals to one of the 11 knowledge-base categories."""
    app_type = (scan_data.get("project") or {}).get("app_type", "").lower()
    markers = source_signals.get("domain_markers", {})
    manifests = {Path(m["path"]).name.lower() for m in scan_data.get("manifests", [])}
    reasons: list[str] = []

    if markers.get("robotics", 0) >= 2:
        reasons.append("Source files contain robotics/ROS/simulation symbols")
        return "robotics", reasons
    if markers.get("ai-agent", 0) >= 2:
        reasons.append("Source files contain agent/tool-call/prompt orchestration symbols")
        return "ai-agent", reasons
    if markers.get("ml", 0) >= 2:
        reasons.append("Source files contain ML training/inference/tensor symbols")
        return "ml", reasons
    if "macos" in app_type or "desktop" in app_type or "tauri.conf.json" in manifests:
        reasons.append(f"Detected desktop/native app_type '{app_type}'")
        return "desktop-app", reasons
    if "web" in app_type or markers.get("web-app", 0) >= 2:
        reasons.append(f"Detected web application signals (app_type='{app_type}')")
        return "web-app", reasons
    if markers.get("infra", 0) >= 2 or any(m.endswith(".tf") for m in manifests):
        reasons.append("Infrastructure-as-Code / container orchestration files detected")
        return "infra", reasons
    if "cli" in app_type or markers.get("cli", 0) >= 1 or source_signals.get("cli_commands"):
        reasons.append("CLI entrypoints or argument parser definitions detected in source/manifests")
        return "cli", reasons
    if markers.get("api-sdk", 0) >= 2:
        reasons.append("API client / SDK request-handling symbols detected in source")
        return "api-sdk", reasons
    if markers.get("dev-tool", 0) >= 2:
        reasons.append("Developer tooling / build / lint patterns detected in source")
        return "dev-tool", reasons
    if any(p.lower() == "citation.cff" for p in scan_data.get("documentation", [])):
        reasons.append("CITATION.cff research artifact metadata present")
        return "research", reasons
    if "library" in app_type or source_signals.get("api_symbols"):
        reasons.append("Reusable library/package structure with exported symbols")
        return "library", reasons

    reasons.append("Defaulting to 'dev-tool' based on general repository layout")
    return "dev-tool", reasons


def build_evidence_topics(
    category: str,
    languages: list[str],
    source_signals: dict,
    scan_data: dict,
) -> list[dict]:
    """Build up to 20 evidence-backed GitHub topics (never keyword stuffing)."""
    candidates: list[dict] = []
    seen: set[str] = set()

    def add(raw_topic: str, evidence: str) -> None:
        slug = _sanitize_topic(raw_topic)
        if not slug or len(slug) < 2 or slug in seen or len(candidates) >= 20:
            return
        seen.add(slug)
        candidates.append({"topic": slug, "evidence": evidence})

    add(category, f"Classified project category: {category}")

    for lang in languages[:4]:
        add(lang, f"Detected primary source language: {lang}")

    pm = scan_data.get("package_manager")
    if pm:
        add(pm, f"Verified package manager/build tool: {pm}")

    if source_signals.get("cli_commands"):
        add("cli", f"Verified CLI commands/flags: {', '.join(source_signals['cli_commands'][:3])}")

    pkg = load_json(Path(scan_data["project"]["path"]) / "package.json") if (
        Path(scan_data["project"]["path"]) / "package.json"
    ).exists() else {}
    for kw in (pkg.get("keywords") or [])[:6]:
        if isinstance(kw, str):
            add(kw, "Declared in package.json keywords")

    # Only promote source-verified domain terms
    for term in source_signals.get("verified_terms", [])[:15]:
        if len(term) >= 4 and term not in ("self", "true", "false"):
            add(term, "Extracted from project source code identifiers")

    return candidates[:20]


def audit_github_metadata(root: Path, scan_data: dict) -> dict:
    """Audit local and (if available) GitHub remote metadata and community files."""
    proj = scan_data.get("project") or {}
    docs_lower = {d.lower(): d for d in scan_data.get("documentation", [])}
    ci_files = scan_data.get("ci", {}).get("github_files", [])
    ci_lower = {f.lower(): f for f in ci_files}

    readme_file = next(
        (docs_lower[k] for k in ("readme.md", "readme.rst", "readme.txt", "readme") if k in docs_lower),
        "",
    )
    license_file = next(
        (docs_lower[k] for k in ("license", "license.md", "license.txt", "copying") if k in docs_lower),
        "",
    )
    security_md = next(
        (p for p in ("SECURITY.md", ".github/SECURITY.md") if (root / p).exists()),
        "",
    )

    health_present: list[str] = []
    health_missing: list[str] = []
    for candidate in COMMUNITY_HEALTH_FILES:
        if (root / candidate).exists() or candidate.lower() in ci_lower or candidate.lower() in docs_lower:
            health_present.append(candidate)
        else:
            health_missing.append(candidate)

    # Check README for docs links
    docs_links: list[str] = []
    if readme_file and (root / readme_file).exists():
        readme_text = read_text(root / readme_file, limit=120000)
        docs_links = sorted(set(re.findall(r"https?://[^\s)\"'>]+", readme_text)))[:20]

    # Optional live GitHub metadata check via gh CLI (non-blocking)
    gh_remote: dict = {"checked": False}
    remotes = scan_data.get("git", {}).get("remotes", [])
    has_gh_remote = any("github.com" in r for r in remotes)
    if has_gh_remote and which("gh"):
        res = run(
            [
                "gh", "repo", "view", "--json",
                "name,description,homepageUrl,repositoryTopics,licenseInfo,defaultBranchRef,latestRelease",
            ],
            cwd=root,
            timeout=10,
        )
        if res.ok and res.stdout.strip():
            try:
                parsed = json.loads(res.stdout)
                gh_remote = {"checked": True, "data": parsed}
            except json.JSONDecodeError:
                gh_remote = {"checked": False, "reason": "Invalid JSON from gh repo view"}
        else:
            gh_remote = {"checked": False, "reason": (res.stderr or "gh repo view unavailable").strip()[:160]}

    gh_data = gh_remote.get("data") or {}
    topics = [
        t.get("name") for t in (gh_data.get("repositoryTopics") or []) if isinstance(t, dict) and t.get("name")
    ]

    metadata = {
        "name": gh_data.get("name") or proj.get("name") or root.name,
        "description": gh_data.get("description") or proj.get("description") or "",
        "topics": topics,
        "homepage_url": gh_data.get("homepageUrl") or proj.get("homepage") or "",
        "license": (gh_data.get("licenseInfo") or {}).get("spdxId") or proj.get("license_field") or license_file,
        "default_branch": (gh_data.get("defaultBranchRef") or {}).get("name") or scan_data.get("git", {}).get("branch") or "",
        "readme": readme_file,
        "releases": {
            "git_tags_count": len(scan_data.get("git", {}).get("tags", [])),
            "latest_tag": (scan_data.get("git", {}).get("tags") or [""])[0],
            "latest_gh_release": (gh_data.get("latestRelease") or {}).get("tagName", ""),
        },
        "docs_links": docs_links,
        "community_health_files": {
            "present": health_present,
            "missing": health_missing,
        },
        "security_md": security_md,
        "gh_remote": gh_remote,
    }

    gaps: list[str] = []
    if not metadata["description"]:
        gaps.append("Missing short repository description in manifest / GitHub settings")
    if not metadata["readme"]:
        gaps.append("Missing README file at repository root")
    if not metadata["license"]:
        gaps.append("Missing LICENSE file or SPDX license metadata")
    if not metadata["security_md"]:
        gaps.append("Missing SECURITY.md vulnerability reporting policy")
    if not topics and has_gh_remote:
        gaps.append("No GitHub repository topics configured (or gh unavailable to verify)")

    metadata["gaps"] = gaps
    return metadata


def analyze_repository(root: Path) -> dict:
    """Run full discoverability analysis on a repository."""
    scan_data = scan(root)
    source_signals = extract_source_signals(root, scan_data)
    category, category_reasons = classify_project_category(scan_data, source_signals)

    languages = [lang["name"] for lang in scan_data.get("languages", []) if lang.get("name")]
    proj = scan_data.get("project") or {}
    name = proj.get("name") or root.name
    short_description = proj.get("description") or ""
    if not short_description and (root / "README.md").exists():
        for line in read_text(root / "README.md", limit=4000).splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith(("#", "!", "[", "<", "---")):
                short_description = stripped[:160]
                break

    topics = build_evidence_topics(category, languages, source_signals, scan_data)
    metadata_audit = audit_github_metadata(root, scan_data)

    kb = load_knowledge_base()
    kb_strategy = (kb.get("project_types") or {}).get(category, {})

    primary_use_cases: list[str] = []
    if source_signals.get("cli_commands"):
        primary_use_cases.append(
            f"Run CLI workflows ({', '.join(source_signals['cli_commands'][:4])})"
        )
    if source_signals.get("api_symbols"):
        primary_use_cases.append(
            f"Import and integrate programmatic APIs ({', '.join(source_signals['api_symbols'][:4])})"
        )
    if not primary_use_cases:
        primary_use_cases.append(f"Use {name} as a {kb_strategy.get('display_name', category)}")

    return {
        "project_root": str(root),
        "identity": {
            "name": name,
            "short_description": short_description,
            "project_category": category,
            "category_reasons": category_reasons,
            "technical_niche": kb_strategy.get("display_name", category),
            "languages": languages,
            "topics": topics,
            "primary_use_cases": primary_use_cases,
            "target_audience": kb_strategy.get("primary_reader", "Developers evaluating this repository"),
            "search_terminology": source_signals.get("verified_terms", [])[:20],
        },
        "metadata_audit": metadata_audit,
        "source_evidence": source_signals,
        "readme_strategy": {
            "category": category,
            "strategy": kb_strategy,
            "recommendations": [
                f"Follow '{category}' hero requirements: " + "; ".join(kb_strategy.get("hero_requirements", [])[:3]),
                "Include required sections: " + ", ".join(kb_strategy.get("required_sections", [])),
                "Avoid anti-patterns: " + "; ".join(kb_strategy.get("anti_patterns", [])[:3]),
            ] if kb_strategy else [],
        },
    }


def main(argv=None) -> int:
    ap = parser(description="gitsy GitHub Discoverability Intelligence Engine")
    ap.add_argument("--project", default=None, help="Path or name of the project directory")
    ap.add_argument("--out", default="", help="Write JSON output to this path as well as stdout")
    args = ap.parse_args(argv)

    root = resolve_project_path(args.project)
    if not root.is_dir():
        die(f"project directory not found: {root}")

    report = analyze_repository(root)
    emit(report, args.out or None)
    return 0


if __name__ == "__main__":
    sys.exit(main())
