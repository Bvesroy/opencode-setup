#!/usr/bin/env python3
"""
GITU Environment & Tool Detector
Detects the active AI coding agent environment, OS platform, available CLI tools,
Git configuration, and GitHub authentication status without assuming any preset stack.
"""

from __future__ import annotations

import _bootstrap  # noqa: F401
import json
import os
import platform
import sys
from pathlib import Path

from gitsy_common import JsonArgumentParser, emit, run, which


def _version_line(cmd: list[str], timeout: int = 5) -> str:
    res = run(cmd, timeout=timeout)
    combined = (res.stdout or res.stderr).strip()
    lines = [ln.strip() for ln in combined.splitlines() if ln.strip()]
    return lines[0][:120] if lines else "installed"


def detect_agent_runtime():
    env = os.environ
    detected = []
    if env.get("CLAUDE_CODE") or env.get("CLAUDE_PROJECT_DIR") or Path.home().joinpath(".claude").exists():
        detected.append("claude-code")
    if env.get("GEMINI_CLI") or env.get("QWEN_SKILL_ROOT") is None and Path.home().joinpath(".gemini").exists():
        detected.append("gemini-cli")
    if env.get("OPENCODE") or Path.home().joinpath(".opencode").exists():
        detected.append("opencode")
    if env.get("QWEN_SKILL_ROOT") or Path.home().joinpath(".qwen").exists():
        detected.append("qwen-code")
    if env.get("KILO_DISABLE_SKILL_SHELL") is not None or Path.home().joinpath(".kilo").exists():
        detected.append("kilo-code")
    if Path.home().joinpath(".agents/skills").exists():
        detected.append("agent-skills-standard")
    return detected or ["generic-cli-agent"]


def detect_tools():
    binaries = [
        "git", "gh", "python3", "uv", "node", "npm", "pnpm", "yarn", "bun",
        "cargo", "rustc", "go", "swift", "xcodebuild", "cmake", "make",
        "mvn", "gradle", "dotnet", "docker", "ffmpeg", "sips", "magick", "convert",
        "playwright", "chromium", "google-chrome", "pytest", "ruff", "flake8",
        "shellcheck", "gitleaks", "trufflehog", "osv-scanner", "actionlint",
        "lychee", "vhs", "syft",
    ]
    version_args = {
        "go": ["version"],
    }
    found = {}
    for b in binaries:
        path = which(b)
        if path:
            args = version_args.get(b, ["--version"])
            found[b] = {"installed": True, "path": path, "version": _version_line([b, *args])}
        else:
            found[b] = {"installed": False, "path": None, "version": None}
    return found


def detect_github_auth(tools):
    env_tokens = {var: bool(os.environ.get(var)) for var in ("GH_TOKEN", "GITHUB_TOKEN")}
    gh_status = {
        "authenticated": False,
        "user": None,
        "method": None,
        "env_tokens": env_tokens,
        "details": "",
    }
    if tools.get("gh", {}).get("installed"):
        res = run(["gh", "auth", "status"], timeout=10)
        combined = f"{res.stdout}\n{res.stderr}".strip()
        if res.ok:
            gh_status["authenticated"] = True
            gh_status["method"] = "gh-cli"
            gh_status["details"] = combined[:300]
            user_res = run(["gh", "api", "user", "--jq", ".login"], timeout=10)
            if user_res.ok and user_res.stdout.strip():
                gh_status["user"] = user_res.stdout.strip()
        else:
            gh_status["details"] = combined[:300]
    if not gh_status["authenticated"]:
        for token_var in ("GH_TOKEN", "GITHUB_TOKEN"):
            if env_tokens[token_var]:
                gh_status["authenticated"] = True
                gh_status["method"] = f"env:{token_var}"
                gh_status["details"] = f"Authenticated via {token_var} environment variable."
                break
    return gh_status


def detect_git_identity():
    name = run(["git", "config", "--get", "user.name"], timeout=5).stdout.strip()
    email = run(["git", "config", "--get", "user.email"], timeout=5).stdout.strip()
    return {"user_name": name or None, "user_email": email or None}


def main(argv=None):
    ap = JsonArgumentParser(description="Detect GITU execution environment and tools.")
    ap.add_argument("--json", action="store_true", help="Output JSON report")
    ap.add_argument("--output", help="Write JSON report to file path")
    args = ap.parse_args(argv)

    tools = detect_tools()
    report = {
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "machine": platform.machine(),
            "python_version": platform.python_version(),
        },
        "detected_agent_platforms": detect_agent_runtime(),
        "git_identity": detect_git_identity(),
        "github_auth": detect_github_auth(tools),
        "tools": tools,
    }

    if args.json or not args.output:
        emit(report, args.output or None)
    else:
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(f"Environment report written to {args.output}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
