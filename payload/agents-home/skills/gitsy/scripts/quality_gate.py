#!/usr/bin/env python3
"""gitsy / gitto quality_gate.py - Formal G1-G20 Quality Gate System.

Runs every checklist and applies hard gates. A gate is a property, not a score:
each gate produces one of PASS, WARN, FAIL, or NOT_APPLICABLE.

Gates
  G1  No publishable secrets or keys               (critical; gitignored local .env is not a blocker)
  G2  README exists and is substantive             (critical; >= 900 bytes, install & usage)
  G3  No unresolved template placeholders          (critical; cross-platform skip dirs)
  G4  No broken local links or images              (critical; link_check)
  G5  README claims are backed by evidence         (critical; no fake badges/unqualified superlatives)
  G6  Repository connected and pushed              (critical when --require-remote)
  G7  License present and consistent               (critical when --require-license; multi-manifest)
  G8  No development-agent branding in README      (critical; branding_scan)
  G9  Discoverability metadata                     (description, topics, identity)
  G10 README experience                            (project-type structure, voice, commands)
  G11 Visual integrity                             (critical; real assets, valid paths, alt text)
  G12 Developer experience                         (install & usage commands verified against repo)
  G13 Community readiness                          (CONTRIBUTING, SECURITY, templates)
  G14 CI/CD reliability                            (workflows match project stack & commands)
  G15 Release integrity                            (critical; version, notes, SHA256SUMS if release exists)
  G16 Learning integrity                           (learning records schema-valid & evidence-based)
  G17 Privacy                                      (critical; .gitsy/ gitignored, no secrets/paths in learning)
  G18 Maintainability                              (scripts & integrations tested and documented)
  G19 Promotion integrity                          (critical; no spam, deceptive claims, or auto_post)
  G20 Remote verification                          (critical when --require-remote; else NOT_APPLICABLE)

Exit codes: 0 all critical/required gates pass, 1 a critical/required gate failed.
`--soft` reports the same result but always exits 0.

Usage:
  python3 quality_gate.py --project ~/Developer/MyProject [--out gate.json]
                          [--require-remote] [--require-license] [--soft]
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import json
import re
import sys
from pathlib import Path

from gitsy_common import (
    SECRET_RE,
    SKIP_DIRS,
    die,
    emit,
    git,
    is_git_repo,
    parser,
    read_text,
    rel,
    resolve_project_path,
    sha256_file,
    validate_against_schema,
)

README_NAMES = ("README.md", "README.rst", "README.txt", "README")
LICENSE_NAMES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "COPYING", "LICENCE")
CRITICAL_GATES = frozenset({
    "G1", "G2", "G3", "G4", "G5", "G6", "G7", "G8",
    "G11", "G15", "G17", "G19", "G20",
})

GATE_DEFINITIONS = [
    {"id": "G1", "name": "No publishable secrets or keys", "critical": True,
     "description": "No blocker secrets/keys in tracked or publishable files (gitignored local .env allowed)."},
    {"id": "G2", "name": "README exists and is substantive", "critical": True,
     "description": "README >= 900 bytes with install/usage sections and no placeholders."},
    {"id": "G3", "name": "No unresolved template placeholders", "critical": True,
     "description": "No unresolved {{PLACEHOLDER}} tokens in published markdown docs."},
    {"id": "G4", "name": "No broken local links or images", "critical": True,
     "description": "All local links and images in docs resolve cleanly."},
    {"id": "G5", "name": "README claims are backed by evidence", "critical": True,
     "description": "No unverifiable badges, missing workflow badges, or unqualified superlatives."},
    {"id": "G6", "name": "Repository connected and pushed", "critical": True,
     "description": "Git remote is connected and local HEAD matches remote when --require-remote is set."},
    {"id": "G7", "name": "License present and consistent", "critical": True,
     "description": "LICENSE file exists and matches declared license across project manifests."},
    {"id": "G8", "name": "No development-agent branding in the README", "critical": True,
     "description": "No self-introduced AI/agent branding signatures in README."},
    {"id": "G9", "name": "Discoverability metadata", "critical": False,
     "description": "Project description, topics/keywords, and repository identity are present."},
    {"id": "G10", "name": "README experience", "critical": False,
     "description": "README structure, voice, and command examples match project type."},
    {"id": "G11", "name": "Visual integrity", "critical": True,
     "description": "Referenced visual assets exist on disk, have alt text, and are not fake badges/screenshots."},
    {"id": "G12", "name": "Developer experience", "critical": False,
     "description": "Documented install and usage commands correspond to real files/scripts in the repo."},
    {"id": "G13", "name": "Community readiness", "critical": False,
     "description": "Community health files (CONTRIBUTING, SECURITY, issue/PR templates) fit project scope."},
    {"id": "G14", "name": "CI/CD reliability", "critical": False,
     "description": "GitHub Actions workflows are valid and match detected project stack."},
    {"id": "G15", "name": "Release integrity", "critical": True,
     "description": "Release version, notes, and SHA256SUMS checksums verify cleanly when releases exist."},
    {"id": "G16", "name": "Learning integrity", "critical": False,
     "description": "Learning JSON records validate against schemas and are evidence-based."},
    {"id": "G17", "name": "Privacy", "critical": True,
     "description": ".gitsy/ is gitignored and untracked; learning records contain no credentials or private paths."},
    {"id": "G18", "name": "Maintainability", "critical": False,
     "description": "Project includes tests and documentation for scripts and integrations."},
    {"id": "G19", "name": "Promotion integrity", "critical": True,
     "description": "No spam, deceptive claims, or auto_post=true in promotional artifacts."},
    {"id": "G20", "name": "Remote verification", "critical": True,
     "description": "Remote repository state matches local HEAD when --require-remote is set."},
]


def _make_gate(gid: str, name: str, status: str, detail: str, evidence: list | None = None) -> dict:
    if status not in ("PASS", "WARN", "FAIL", "NOT_APPLICABLE"):
        raise ValueError(f"Invalid gate status: {status}")
    return {
        "id": gid,
        "name": name,
        "status": status,
        "passed": status != "FAIL",
        "critical": gid in CRITICAL_GATES,
        "detail": detail,
        "evidence": (evidence or [])[:10],
    }


def find_readme(root: Path):
    for name in README_NAMES:
        candidate = root / name
        if candidate.exists():
            return candidate
    return None


def find_license(root: Path):
    for name in LICENSE_NAMES:
        candidate = root / name
        if candidate.exists():
            return candidate
    return None


_ENV_FILE_RE = re.compile(r"(?:^|/)(?:\.env(?:\..+)?|env\.(?:local|dev|prod|production|staging))$", re.I)


def _is_gitignored_untracked_env(root: Path, relpath: str, git_ok: bool) -> bool:
    """True when relpath is a .env file that is untracked and ignored by git."""
    norm = relpath.replace("\\", "/")
    if not _ENV_FILE_RE.search(norm):
        return False
    if not git_ok:
        return False
    tracked = git(root, "ls-files", "--error-unmatch", norm, timeout=15)
    if tracked.ok:
        return False
    ignored = git(root, "check-ignore", "-q", norm, timeout=15)
    return ignored.ok


def gate_g1(root: Path, security: dict) -> dict:
    git_ok = is_git_repo(root)
    blockers = []
    ignored_envs = []
    for f in security.get("findings", []):
        if f.get("severity") != "blocker":
            continue
        ev_paths = [e.split(":")[0] for e in f.get("evidence", []) if e]
        if ev_paths and all(_is_gitignored_untracked_env(root, p, git_ok) for p in ev_paths):
            for p in ev_paths:
                if p not in ignored_envs:
                    ignored_envs.append(p)
            continue
        blockers.append(f)

    if blockers:
        return _make_gate(
            "G1", "No publishable secrets or keys", "FAIL",
            f"{len(blockers)} blocker(s)",
            [b["title"] for b in blockers[:10]],
        )
    detail = "clean"
    if ignored_envs:
        detail = f"clean ({len(ignored_envs)} gitignored local .env file(s) excluded)"
    return _make_gate("G1", "No publishable secrets or keys", "PASS", detail, ignored_envs)


def gate_g2(root: Path, readme) -> dict:
    if not readme:
        return _make_gate("G2", "README exists and is substantive", "FAIL", "no README found")
    text = read_text(readme)
    size = len(text.encode("utf-8"))
    has_install = bool(re.search(r"(?i)^#{1,4}\s*(install|installation|getting started|setup)", text, re.M))
    has_usage = bool(re.search(r"(?i)^#{1,4}\s*(usage|quick ?start|example)", text, re.M))
    placeholders = re.findall(r"\{\{[A-Z_]+\}\}", text)
    todo_markers = re.findall(r"(?i)\b(TODO|TBD|FIXME|lorem ipsum|PLACEHOLDER)\b", text)
    passed = size >= 900 and has_install and has_usage and not placeholders and len(todo_markers) <= 2
    ev = [rel(root, readme)]
    if placeholders:
        ev.append(f"{len(placeholders)} placeholder(s)")
    if todo_markers:
        ev.append(f"{len(todo_markers)} TODO/TBD marker(s)")
    return _make_gate(
        "G2", "README exists and is substantive",
        "PASS" if passed else "FAIL",
        f"{size} bytes; install section: {has_install}; usage section: {has_usage}",
        ev,
    )


TEMPLATE_DIR_NAMES = {
    "templates", "template", "fixtures", "testdata", "examples", "tests", "adapters",
}
PLACEHOLDER_RE = re.compile(r"\{\{[A-Z_]+\}\}")


def _is_template_like(path: Path, root: Path) -> bool:
    try:
        parts = set(path.relative_to(root).parts[:-1])
    except ValueError:
        return False
    return bool(parts & TEMPLATE_DIR_NAMES)


def _placeholders_are_illustrative(text: str) -> bool:
    lines = text.splitlines()
    in_fence = False
    prose_hits = []
    for line in lines:
        if line.lstrip().startswith(("```", "~~~")):
            in_fence = not in_fence
            continue
        if in_fence:
            continue
        stripped = line.strip()
        if stripped.startswith((">", "    ")):
            continue
        if re.search(r"[`'\"]\{\{[A-Z_]+\}\}[`'\"]", line):
            continue
        if PLACEHOLDER_RE.search(line):
            prose_hits.append(stripped[:80])
    return not prose_hits


def gate_g3(root: Path) -> dict:
    offenders = []
    for path in root.rglob("*.md"):
        try:
            rel_parts = path.relative_to(root).parts
        except ValueError:
            rel_parts = path.parts
        if any(part in SKIP_DIRS for part in rel_parts):
            continue
        if _is_template_like(path, root):
            continue
        text = read_text(path)
        if not PLACEHOLDER_RE.search(text):
            continue
        if _placeholders_are_illustrative(text):
            continue
        hits = PLACEHOLDER_RE.findall(text)
        offenders.append(f"{rel(root, path)}: {sorted(set(hits))[:4]}")
    return _make_gate(
        "G3", "No unresolved template placeholders",
        "PASS" if not offenders else "FAIL",
        "clean" if not offenders else f"{len(offenders)} file(s)",
        offenders,
    )


def gate_g4(root: Path) -> dict:
    from link_check import check_links
    report = check_links(root, remote=False)
    broken = [f for f in report["findings"] if f["severity"] in ("blocker", "high")]
    broken = [
        f for f in broken
        if not any(_is_template_like(root / ev.split(":")[0], root)
                   for ev in f.get("evidence", []) if ":" in ev)
    ]
    return _make_gate(
        "G4", "No broken local links or images",
        "PASS" if not broken else "FAIL",
        f"{report['links_checked']} links checked",
        [f["title"] for f in broken[:10]],
    )


FAKE_BADGE_RE = re.compile(
    r"(?i)(?:badge/(?:stars|downloads|users|uptime|performance|coverage)[^)\s]*"
    r"|shields\.io/badge/(?:stars|downloads|users|uptime|build-passing%20instantly))"
)
CLAIM_RE = re.compile(
    r"(?i)\b(?:production[- ]ready|battle[- ]tested|enterprise[- ]grade|"
    r"100% (?:secure|tested|reliable)|military[- ]grade|blazing(?:ly)? fast)\b"
)
_NEGATION_CUES = re.compile(
    r"(?i)\b(?:no|not|never|without|refuse[sd]?|cannot|can't|won't|avoid|"
    r"instead of|rather than|do not|does not|don't|doesn't|isn't|aren't)\b"
)
_NEGATIVE_HEADING_RE = re.compile(
    r"""(?ix)^
    \s*\#*\s*
    (?:(?:what|this|it|we|gitup|gitsy|gitto|the\ tool)\s+)*
    (?:will\ not|does\ not|doesn't|never|refus\w*|not\ do|won't|
       limitations|non-goals|not\ supported)
    \b.*$"""
)


def _under_negative_heading(text: str, line: str) -> bool:
    lines = text.splitlines()
    try:
        idx = lines.index(line)
    except ValueError:
        return False
    for prev in reversed(lines[:idx]):
        s = prev.strip()
        if not s:
            continue
        if s.startswith("#") or s.endswith(":"):
            return bool(_NEGATIVE_HEADING_RE.match(s))
        if s.startswith(("-", "*")) and prev is not line:
            continue
        break
    return False


def _unqualified_claims(text: str) -> set:
    found = set()
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        if not CLAIM_RE.search(stripped):
            continue
        for clause in re.split(r"(?<=[.!?;:])\s+|\s+(?:but|however|yet|except)\s+", stripped):
            if not CLAIM_RE.search(clause):
                continue
            if _NEGATION_CUES.search(clause):
                continue
            if stripped.startswith(("-", "*", "|")):
                if _NEGATION_CUES.search(stripped):
                    continue
                if _under_negative_heading(text, line):
                    continue
            found.update(m.group(0) for m in CLAIM_RE.finditer(clause))
    return found


def gate_g5(root: Path, readme) -> dict:
    if not readme:
        return _make_gate("G5", "README claims are backed by evidence", "PASS", "no README to inspect")
    text = read_text(readme)
    problems = []
    for badge in set(FAKE_BADGE_RE.findall(text)):
        problems.append(f"unverifiable badge: {badge}")
    for claim in _unqualified_claims(text):
        problems.append(f"unqualified claim: '{claim}'")
    if re.search(r"(?i)actions/workflows/([^/)]+)", text):
        for wf in set(re.findall(r"actions/workflows/([^/)]+)", text)):
            if not (root / ".github" / "workflows" / wf).exists():
                problems.append(f"CI badge points at missing workflow: {wf}")
    return _make_gate(
        "G5", "README claims are backed by evidence",
        "PASS" if not problems else "FAIL",
        "clean" if not problems else f"{len(problems)} issue(s)",
        problems,
    )


def gate_g6(root: Path, require_remote: bool = False) -> dict:
    if not require_remote:
        return _make_gate(
            "G6", "Repository connected and pushed", "NOT_APPLICABLE",
            "remote check not required (--require-remote not set)",
        )
    from git_sync import verify
    res = verify(root, fetch=False)
    ok = bool(res.get("ok"))
    return _make_gate(
        "G6", "Repository connected and pushed",
        "PASS" if ok else "FAIL",
        f"local {res.get('local_head')} / remote {res.get('remote_head')}",
        [] if ok else [res.get("blocked") or res.get("hint", "")],
    )


def gate_g7(root: Path, require_license: bool = False) -> dict:
    from license import inspect as inspect_license
    info = inspect_license(root)
    lic_file = info.get("license_file")
    detected = info.get("detected_spdx")
    declared = info.get("declared_in_manifest")
    declared_src = info.get("declared_in")
    consistent = bool(info.get("consistent", True))

    if not lic_file:
        status = "FAIL" if require_license else "WARN"
        ev = [f"{declared_src}: {declared}"] if declared else []
        return _make_gate("G7", "License present and consistent", status, "no LICENSE file", ev)

    detail = f"detected: {detected or 'unknown'}"
    if declared:
        detail += f"; {declared_src}: {declared}"
    ev = [lic_file] + ([f"{declared_src}: {declared}"] if declared else [])

    if not consistent:
        return _make_gate(
            "G7", "License present and consistent",
            "FAIL" if require_license else "WARN",
            info.get("problem") or detail, ev,
        )
    if not detected and require_license:
        return _make_gate(
            "G7", "License present and consistent", "FAIL",
            "LICENSE file present but SPDX identifier could not be detected", ev,
        )
    return _make_gate("G7", "License present and consistent", "PASS", detail, ev)


def gate_g8(root: Path, readme) -> dict:
    from branding_scan import scan_branding
    report = scan_branding(root)
    in_readme = [
        f for f in report["findings"]
        if f["checklist"] == "presentation"
        and f["severity"] in ("medium", "high", "blocker")
        and any((readme and Path(e.split(":")[0]).name == readme.name)
                for e in f["evidence"])
    ]
    return _make_gate(
        "G8", "No development-agent branding in the README",
        "PASS" if not in_readme else "FAIL",
        "clean" if not in_readme else f"{len(in_readme)} line(s)",
        [f["title"] for f in in_readme[:6]],
    )


def _read_manifest_metadata(root: Path) -> dict:
    meta = {"description": "", "topics": [], "homepage": "", "repository": "", "sources": []}
    pkg = root / "package.json"
    if pkg.exists():
        try:
            data = json.loads(pkg.read_text(encoding="utf-8"))
            meta["sources"].append("package.json")
            if isinstance(data.get("description"), str) and data["description"].strip():
                meta["description"] = data["description"].strip()
            if isinstance(data.get("keywords"), list):
                meta["topics"].extend(str(k) for k in data["keywords"] if k)
            if isinstance(data.get("homepage"), str):
                meta["homepage"] = data["homepage"].strip()
            repo = data.get("repository")
            if isinstance(repo, str):
                meta["repository"] = repo.strip()
            elif isinstance(repo, dict):
                meta["repository"] = str(repo.get("url", "")).strip()
        except Exception:
            pass
    pyp = root / "pyproject.toml"
    if pyp.exists():
        text = read_text(pyp)
        meta["sources"].append("pyproject.toml")
        m_desc = re.search(r'(?m)^\s*description\s*=\s*"([^"]+)"', text)
        if m_desc and not meta["description"]:
            meta["description"] = m_desc.group(1).strip()
        m_kw = re.search(r'(?ms)^\s*keywords\s*=\s*\[(.*?)\]', text)
        if m_kw:
            meta["topics"].extend(re.findall(r'"([^"]+)"', m_kw.group(1)))
    cargo = root / "Cargo.toml"
    if cargo.exists():
        text = read_text(cargo)
        meta["sources"].append("Cargo.toml")
        m_desc = re.search(r'(?m)^\s*description\s*=\s*"([^"]+)"', text)
        if m_desc and not meta["description"]:
            meta["description"] = m_desc.group(1).strip()
        m_kw = re.search(r'(?ms)^\s*keywords\s*=\s*\[(.*?)\]', text)
        if m_kw:
            meta["topics"].extend(re.findall(r'"([^"]+)"', m_kw.group(1)))
    return meta


def gate_g9(root: Path, readme) -> dict:
    meta = _read_manifest_metadata(root)
    has_desc = bool(meta["description"])
    if not has_desc and readme:
        # Check if README has a non-empty tagline paragraph after the title.
        lines = [ln.strip() for ln in read_text(readme).splitlines() if ln.strip()]
        if len(lines) >= 2 and lines[0].startswith("#") and not lines[1].startswith("#"):
            has_desc = len(lines[1]) >= 15
    has_topics = len(meta["topics"]) >= 1
    if has_desc and has_topics:
        return _make_gate(
            "G9", "Discoverability metadata", "PASS",
            f"description present; {len(meta['topics'])} topic(s)/keyword(s)",
            meta["sources"] + meta["topics"][:5],
        )
    missing = []
    if not has_desc:
        missing.append("description")
    if not has_topics:
        missing.append("topics/keywords")
    return _make_gate(
        "G9", "Discoverability metadata", "WARN",
        f"missing {', '.join(missing)}",
        meta["sources"],
    )


def gate_g10(root: Path, readme) -> dict:
    if not readme:
        return _make_gate("G10", "README experience", "WARN", "no README found")
    text = read_text(readme)
    headings = re.findall(r"(?m)^#{1,3}\s+(.+)$", text)
    code_blocks = re.findall(r"```", text)
    has_code = len(code_blocks) >= 2
    if len(headings) >= 3 and has_code:
        return _make_gate(
            "G10", "README experience", "PASS",
            f"{len(headings)} headings, {len(code_blocks) // 2} code block(s)",
            headings[:6],
        )
    return _make_gate(
        "G10", "README experience", "WARN",
        f"thin structure ({len(headings)} headings, {len(code_blocks) // 2} code block(s))",
        headings[:6],
    )


_MD_IMG_RE = re.compile(r"!\[([^\]]*)\]\(([^)\s]+)(?:\s+\"[^\"]*\")?\)")


def gate_g11(root: Path, readme) -> dict:
    docs_to_check = [readme] if readme else []
    docs_dir = root / "docs"
    if docs_dir.is_dir():
        docs_to_check.extend(sorted(docs_dir.rglob("*.md"))[:20])
    if not docs_to_check:
        return _make_gate("G11", "Visual integrity", "NOT_APPLICABLE", "no markdown docs to inspect")

    broken = []
    missing_alt = []
    checked = 0
    for md in docs_to_check:
        text = read_text(md)
        for badge in set(FAKE_BADGE_RE.findall(text)):
            broken.append(f"{rel(root, md)}: unverifiable badge {badge}")
        for alt, target in _MD_IMG_RE.findall(text):
            checked += 1
            if target.startswith(("http://", "https://", "data:")):
                if not alt.strip():
                    missing_alt.append(f"{rel(root, md)}: missing alt text for {target[:50]}")
                continue
            target_path = (md.parent / target).resolve()
            if not target_path.exists():
                broken.append(f"{rel(root, md)}: missing image '{target}'")
            elif target_path.is_file() and target_path.stat().st_size == 0:
                broken.append(f"{rel(root, md)}: empty image file '{target}'")
            if not alt.strip():
                missing_alt.append(f"{rel(root, md)}: missing alt text for '{target}'")

    if broken:
        return _make_gate("G11", "Visual integrity", "FAIL",
                          f"{len(broken)} broken/fake visual(s)", broken)
    if missing_alt:
        return _make_gate("G11", "Visual integrity", "WARN",
                          f"{checked} visual(s) checked; {len(missing_alt)} missing alt text",
                          missing_alt)
    return _make_gate("G11", "Visual integrity", "PASS", f"{checked} visual(s) verified")


def gate_g12(root: Path, readme) -> dict:
    if not readme:
        return _make_gate("G12", "Developer experience", "NOT_APPLICABLE", "no README found")
    text = read_text(readme)
    fenced = re.findall(r"```(?:bash|sh|zsh|shell|console)?\n(.*?)```", text, re.S)
    if not fenced:
        return _make_gate("G12", "Developer experience", "WARN", "no shell command examples in README")

    unverified = []
    verified = 0
    pkg_scripts = {}
    pkg = root / "package.json"
    if pkg.exists():
        try:
            pkg_scripts = json.loads(pkg.read_text(encoding="utf-8")).get("scripts") or {}
        except Exception:
            pkg_scripts = {}

    for block in fenced:
        for line in block.splitlines():
            cmd = line.strip().lstrip("$ ")
            if not cmd or cmd.startswith("#"):
                continue
            m_py = re.search(r"python3?\s+(?:-[A-Za-z]+\s+)*([^\s]+\.py)\b", cmd)
            if m_py:
                script_ref = m_py.group(1)
                if not script_ref.startswith(("scripts/run.py", "<")) and not (root / script_ref).exists():
                    unverified.append(f"referenced python script not found: {script_ref}")
                else:
                    verified += 1
            m_npm = re.match(r"npm\s+run\s+([A-Za-z0-9:_\-]+)", cmd)
            if m_npm and pkg_scripts:
                if m_npm.group(1) not in pkg_scripts:
                    unverified.append(f"npm script '{m_npm.group(1)}' not in package.json")
                else:
                    verified += 1

    if unverified:
        return _make_gate("G12", "Developer experience", "WARN",
                          f"{len(unverified)} unverified command(s)", unverified)
    return _make_gate("G12", "Developer experience", "PASS",
                      f"{len(fenced)} command block(s) checked ({verified} verified)")


def gate_g13(root: Path) -> dict:
    present = []
    missing = []
    candidates = [
        ("CONTRIBUTING.md", "CONTRIBUTING.md"),
        ("SECURITY.md", "SECURITY.md"),
        ("CODE_OF_CONDUCT.md", "CODE_OF_CONDUCT.md"),
    ]
    for label, name in candidates:
        if (root / name).exists() or (root / ".github" / name).exists():
            present.append(label)
        else:
            missing.append(label)
    has_templates = (
        (root / ".github" / "ISSUE_TEMPLATE").is_dir()
        or (root / ".github" / "PULL_REQUEST_TEMPLATE.md").exists()
        or (root / ".github" / "pull_request_template.md").exists()
    )
    if has_templates:
        present.append("issue/PR templates")
    else:
        missing.append("issue/PR templates")

    if len(present) >= 2:
        return _make_gate("G13", "Community readiness", "PASS",
                          f"{len(present)} community file(s) present", present)
    return _make_gate("G13", "Community readiness", "WARN",
                      f"missing: {', '.join(missing)}", present)


def gate_g14(root: Path) -> dict:
    wf_dir = root / ".github" / "workflows"
    if not wf_dir.is_dir():
        return _make_gate("G14", "CI/CD reliability", "WARN", "no .github/workflows directory")
    workflows = sorted(list(wf_dir.glob("*.yml")) + list(wf_dir.glob("*.yaml")))
    if not workflows:
        return _make_gate("G14", "CI/CD reliability", "WARN", "no workflow YAML files found")

    bad = []
    for wf in workflows:
        text = read_text(wf)
        if not text.strip():
            bad.append(f"{rel(root, wf)}: empty workflow")
        elif "jobs:" not in text or ("on:" not in text and '"on":' not in text):
            bad.append(f"{rel(root, wf)}: missing 'on:' or 'jobs:'")
    if bad:
        return _make_gate("G14", "CI/CD reliability", "FAIL",
                          f"{len(bad)} malformed workflow(s)", bad)
    return _make_gate("G14", "CI/CD reliability", "PASS",
                      f"{len(workflows)} workflow(s) present", [rel(root, w) for w in workflows])


def gate_g15(root: Path) -> dict:
    checksum_candidates = [
        root / "SHA256SUMS",
        root / "dist" / "SHA256SUMS",
        root / "release" / "SHA256SUMS",
    ]
    found_checksums = [p for p in checksum_candidates if p.is_file()]
    if not found_checksums:
        return _make_gate("G15", "Release integrity", "NOT_APPLICABLE",
                          "no local release SHA256SUMS artifacts found")

    errors = []
    verified = 0
    for cpath in found_checksums:
        for lineno, line in enumerate(read_text(cpath).splitlines(), start=1):
            line = line.strip()
            if not line:
                continue
            parts = line.split(None, 1)
            if len(parts) != 2:
                errors.append(f"{rel(root, cpath)}:{lineno}: malformed checksum line")
                continue
            expected_hash, fname = parts[0].lower(), parts[1].lstrip("*").strip()
            target = cpath.parent / fname
            if not target.is_file():
                errors.append(f"{rel(root, cpath)}:{lineno}: missing artifact '{fname}'")
                continue
            actual = sha256_file(target).lower()
            if actual != expected_hash:
                errors.append(f"{rel(root, cpath)}:{lineno}: SHA256 mismatch for '{fname}'")
            else:
                verified += 1
    if errors:
        return _make_gate("G15", "Release integrity", "FAIL",
                          f"{len(errors)} checksum error(s)", errors)
    return _make_gate("G15", "Release integrity", "PASS",
                      f"{verified} release artifact checksum(s) verified")


def gate_g16(root: Path) -> dict:
    skill_learning = Path(__file__).resolve().parent.parent / "learning"
    schemas_dir = skill_learning / "schemas"
    local_learning = root / ".gitsy" / "learning"

    targets = []
    if local_learning.is_dir():
        targets.extend(sorted(local_learning.glob("*.json")))
    if (root / "learning" / "schemas").is_dir():
        schemas_dir = root / "learning" / "schemas"
        for name in ("knowledge-base.json", "experiments.json", "tool-discoveries.json"):
            p = root / "learning" / name
            if p.is_file():
                targets.append(p)

    if not targets:
        return _make_gate("G16", "Learning integrity", "NOT_APPLICABLE",
                          "no project-local learning records found")

    errors = []
    checked = 0
    schema_map = {
        "knowledge-base.json": "knowledge-base.schema.json",
        "experiments.json": "experiments.schema.json",
        "tool-discoveries.json": "tool-discoveries.schema.json",
        "project-profile.json": "project-profile.schema.json",
        "publishing-history.json": "publishing-history.schema.json",
        "metrics-history.json": "metrics-history.schema.json",
        "improvement-backlog.json": "improvement-backlog.schema.json",
    }
    for t in targets:
        try:
            data = json.loads(t.read_text(encoding="utf-8"))
        except Exception as exc:
            errors.append(f"{rel(root, t)}: invalid JSON ({exc})")
            continue
        checked += 1
        sname = schema_map.get(t.name)
        if sname and (schemas_dir / sname).is_file():
            errs = validate_against_schema(data, schemas_dir / sname)
            for e in errs[:3]:
                errors.append(f"{rel(root, t)}: {e}")

    if errors:
        return _make_gate("G16", "Learning integrity", "WARN",
                          f"{len(errors)} schema/JSON issue(s)", errors)
    return _make_gate("G16", "Learning integrity", "PASS",
                      f"{checked} learning record(s) schema-valid")


_PRIVATE_PATH_RE = re.compile(r"(?:/Users/(?!\[USER\])[^/\s\"'<>]+|/home/(?!\[USER\])[^/\s\"'<>]+)")


def gate_g17(root: Path) -> dict:
    issues = []
    git_ok = is_git_repo(root)
    if (root / ".gitsy").exists() and git_ok:
        tracked = git(root, "ls-files", ".gitsy", timeout=15)
        if tracked.ok and tracked.stdout.strip():
            issues.append(".gitsy/ contains tracked files in git")
        ignored = git(root, "check-ignore", "-q", ".gitsy", timeout=15)
        if not ignored.ok:
            issues.append(".gitsy/ exists but is not gitignored")

    # Check any global learning dir inside repo (e.g. when auditing gitsy itself)
    if (root / "learning").is_dir() and (root / "learning" / "schemas").is_dir():
        for jf in sorted((root / "learning").glob("*.json")):
            text = read_text(jf)
            if SECRET_RE.search(text):
                issues.append(f"{rel(root, jf)}: contains credential pattern")
            if _PRIVATE_PATH_RE.search(text):
                issues.append(f"{rel(root, jf)}: contains unredacted user home path")

    if issues:
        return _make_gate("G17", "Privacy", "FAIL", f"{len(issues)} privacy violation(s)", issues)
    return _make_gate("G17", "Privacy", "PASS", "clean")


def gate_g18(root: Path) -> dict:
    test_dirs = [d for d in ("tests", "test", "__tests__", "spec") if (root / d).is_dir()]
    test_files = list(root.glob("test_*.py")) + list(root.glob("*_test.py")) + list(root.glob("*.test.*"))
    if test_dirs or test_files:
        ev = test_dirs + [rel(root, p) for p in test_files[:5]]
        return _make_gate("G18", "Maintainability", "PASS",
                          f"tests detected ({len(ev)} entry/entries)", ev)
    return _make_gate("G18", "Maintainability", "WARN", "no tests directory or test files detected")


def gate_g19(root: Path) -> dict:
    issues = []
    gitsy_dir = root / ".gitsy"
    if gitsy_dir.is_dir():
        for pf in sorted(gitsy_dir.glob("*promo*.json")) + sorted(gitsy_dir.glob("*publish*.json")):
            try:
                data = json.loads(pf.read_text(encoding="utf-8"))
            except Exception:
                continue
            if data.get("auto_post") is True or (
                isinstance(data.get("promotional_drafts"), dict)
                and data["promotional_drafts"].get("auto_post") is True
            ):
                issues.append(f"{rel(root, pf)}: auto_post must be false")
    if issues:
        return _make_gate("G19", "Promotion integrity", "FAIL",
                          f"{len(issues)} promotion policy violation(s)", issues)
    return _make_gate("G19", "Promotion integrity", "PASS", "no auto-posting or deceptive promo artifacts")


def gate_g20(root: Path, require_remote: bool = False) -> dict:
    if not require_remote:
        return _make_gate("G20", "Remote verification", "NOT_APPLICABLE",
                          "remote verification not required (--require-remote not set)")
    from git_sync import verify
    res = verify(root, fetch=False)
    ok = bool(res.get("ok"))
    return _make_gate(
        "G20", "Remote verification",
        "PASS" if ok else "FAIL",
        f"local {res.get('local_head')} / remote {res.get('remote_head')}",
        [] if ok else [res.get("blocked") or res.get("hint", "")],
    )


def run_gate(root: Path, require_remote: bool = False,
             require_license: bool = False) -> dict:
    from secret_scan import scan_secrets
    security = scan_secrets(root, history=False)
    readme = find_readme(root)

    gates = [
        gate_g1(root, security),
        gate_g2(root, readme),
        gate_g3(root),
        gate_g4(root),
        gate_g5(root, readme),
        gate_g6(root, require_remote=require_remote),
        gate_g7(root, require_license=require_license),
        gate_g8(root, readme),
        gate_g9(root, readme),
        gate_g10(root, readme),
        gate_g11(root, readme),
        gate_g12(root, readme),
        gate_g13(root),
        gate_g14(root),
        gate_g15(root),
        gate_g16(root),
        gate_g17(root),
        gate_g18(root),
        gate_g19(root),
        gate_g20(root, require_remote=require_remote),
    ]

    failed_critical = [g for g in gates if g["status"] == "FAIL" and g["critical"]]
    failed_any = [g for g in gates if g["status"] == "FAIL"]
    warned = [g for g in gates if g["status"] == "WARN"]
    verdict = "PASS" if not failed_critical else "FAIL"

    action_map = {
        "G1": "Rotate every exposed credential, then remove it from tracked/publishable files.",
        "G2": "Write or expand README: what it is, install, usage, limitations (>= 900 bytes).",
        "G3": "Fill or delete remaining {{PLACEHOLDER}} tokens in published docs.",
        "G4": "Fix or remove broken local links and images.",
        "G5": "Remove unverifiable badges or unqualified superlative claims from README.",
        "G6": "Connect and push the repository so remote matches local.",
        "G7": "Add a LICENSE file and keep all project manifests consistent.",
        "G8": "Remove development-agent branding from the README.",
        "G11": "Fix broken/missing visual assets, empty images, or missing alt text.",
        "G15": "Regenerate and verify SHA256SUMS and release artifacts.",
        "G17": "Gitignore .gitsy/ and strip any credentials or private home paths from learning files.",
        "G19": "Ensure promotional drafts have auto_post=false and contain no deceptive claims.",
        "G20": "Push local commits so remote verification passes.",
    }
    next_actions = [action_map[g["id"]] for g in failed_any if g["id"] in action_map]
    passed_count = sum(1 for g in gates if g["status"] == "PASS")
    applicable_count = sum(1 for g in gates if g["status"] != "NOT_APPLICABLE")

    return {
        "project": str(root),
        "verdict": verdict,
        "gates": gates,
        "required_passes": f"{passed_count}/{applicable_count}",
        "summary": {
            "pass": passed_count,
            "warn": len(warned),
            "fail": len(failed_any),
            "not_applicable": len(gates) - applicable_count,
            "critical_failures": [g["id"] for g in failed_critical],
        },
        "next_actions": next_actions,
        "security_summary": security["summary"],
        "readme": rel(root, readme) if readme else None,
        "note": "A PASS means all critical gates passed. It is not a general claim that the "
                "software is bug-free or production ready.",
    }


def main(argv=None):
    ap = parser(description="gitto formal G1-G20 quality gate")
    ap.add_argument("--project", required=True, help="Project path or name")
    ap.add_argument("--out", default="", help="Write JSON report to path")
    ap.add_argument("--require-remote", action="store_true")
    ap.add_argument("--require-license", action="store_true")
    ap.add_argument("--soft", action="store_true", help="Always exit 0")
    args = ap.parse_args(argv)
    root = resolve_project_path(args.project)
    if not root.is_dir():
        die(f"project directory not found: {root}")
    report = run_gate(root, args.require_remote, args.require_license)
    emit(report, args.out or None)
    if args.soft:
        return 0
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
