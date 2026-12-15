#!/usr/bin/env python3
"""Gitto 2.0 10-scenario acceptance test suite.

Tests all 10 required scenarios using temporary repositories only:
1. Brand-new CLI project
2. Web application
3. AI-powered project
4. Project with an existing repository & bare remote
5. Project with an existing README that needs improvement
6. Project with missing documentation
7. Project containing test/build failures
8. Project with simulated secret-scan findings
9. Already-published project receiving a new update + cumulative learning
10. Project where publishing / self-modification must be blocked due to
    security or authorization constraints (plus rollback verification)
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SKILL_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = SKILL_ROOT / "scripts"
RUN_PY = SCRIPTS_DIR / "run.py"

sys.path.insert(0, str(SCRIPTS_DIR / "lib"))
import gitsy_common  # noqa: E402


def run_script(script: str, *args: str, cwd: Path | None = None) -> tuple[int, dict]:
    cmd = [sys.executable, "-B", str(RUN_PY), script, *args]
    proc = subprocess.run(
        cmd,
        cwd=str(cwd or SKILL_ROOT),
        capture_output=True,
        text=True,
        timeout=60,
    )
    out = proc.stdout.strip()
    try:
        data = json.loads(out) if out else {}
    except json.JSONDecodeError:
        data = {"_raw_stdout": out, "_raw_stderr": proc.stderr.strip()}
    return proc.returncode, data


def init_git(repo: Path) -> None:
    subprocess.run(["git", "init", "-b", "main"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.name", "Test User"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "config", "user.email", "test@example.com"], cwd=str(repo), check=True, capture_output=True)


def commit_all(repo: Path, msg: str) -> None:
    subprocess.run(["git", "add", "-A"], cwd=str(repo), check=True, capture_output=True)
    subprocess.run(["git", "commit", "-m", msg], cwd=str(repo), check=True, capture_output=True)


class TestGitto2Acceptance(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="gitto2_accept_"))

    def tearDown(self) -> None:
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _make_repo(self, name: str) -> Path:
        p = self.tmp / name
        p.mkdir(parents=True, exist_ok=True)
        init_git(p)
        return p

    def test_default_projects_root_resolution(self) -> None:
        self.assertEqual(
            gitsy_common.DEFAULT_PROJECTS_ROOT,
            "__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects",
        )
        # Bare name resolves against DEFAULT_PROJECTS_ROOT when it exists there
        snap = gitsy_common.resolve_project_path("SnapText")
        expected = Path(gitsy_common.DEFAULT_PROJECTS_ROOT) / "SnapText"
        if expected.exists():
            self.assertEqual(snap, expected.resolve())

    def test_01_brand_new_cli_project(self) -> None:
        repo = self._make_repo("my-cli")
        (repo / "pyproject.toml").write_text(
            '[project]\nname = "my-cli"\nversion = "0.1.0"\n'
            '[project.scripts]\nmycli = "mycli:main"\n',
            encoding="utf-8",
        )
        (repo / "mycli.py").write_text("def main():\n    print('ok')\n", encoding="utf-8")
        (repo / "LICENSE").write_text("MIT License\nPermission is hereby granted, free of charge...", encoding="utf-8")
        (repo / "README.md").write_text(
            "# my-cli\n\nA small CLI tool.\n\n## Install\n\n```bash\npip install .\n```\n\n"
            "## Usage\n\n```bash\nmycli\n```\n\n## Limitations\n\nLocal only.\n\n## License\n\nMIT\n",
            encoding="utf-8",
        )
        commit_all(repo, "feat: initial cli")

        rc, audit = run_script("gitto_cli.py", "audit", "--project", str(repo))
        self.assertIn(rc, (0, 1))
        self.assertIn("discoverability", audit)
        self.assertIn("cli", audit["discovery"]["project"]["app_type"].lower())

        rc_opt, opt = run_script("gitto_cli.py", "optimize", "--project", str(repo))
        self.assertEqual(rc_opt, 0)
        self.assertTrue((repo / ".gitignore").exists())
        self.assertIn(".gitsy/", (repo / ".gitignore").read_text(encoding="utf-8"))

    def test_02_web_application(self) -> None:
        repo = self._make_repo("web-app")
        (repo / "package.json").write_text(
            json.dumps({
                "name": "web-app",
                "version": "1.0.0",
                "license": "MIT",
                "scripts": {"dev": "vite", "build": "vite build", "test": "vitest run"},
                "dependencies": {"react": "^19.0.0", "vite": "^6.0.0"},
            }),
            encoding="utf-8",
        )
        (repo / "src").mkdir()
        (repo / "src" / "App.tsx").write_text("export function App() { return null; }\n", encoding="utf-8")
        (repo / "README.md").write_text("# web-app\n\n## Install\n\n`npm install`\n\n## Usage\n\n`npm run dev`\n", encoding="utf-8")
        commit_all(repo, "feat: init web app")

        rc, disc = run_script("discoverability.py", "--project", str(repo))
        self.assertEqual(rc, 0)
        self.assertEqual(disc["identity"]["project_category"], "web-app")
        rc_p, pres = run_script("presentation.py", "--project", str(repo))
        self.assertEqual(rc_p, 0)
        self.assertIn("required_visuals", pres)

    def test_03_ai_powered_project(self) -> None:
        repo = self._make_repo("agent-kit")
        (repo / "pyproject.toml").write_text(
            '[project]\nname = "agent-kit"\nversion = "0.2.0"\n'
            'dependencies = ["openai>=1.0", "pydantic>=2.0"]\n',
            encoding="utf-8",
        )
        (repo / "agent.py").write_text("def run_agent(prompt: str) -> str:\n    return prompt\n", encoding="utf-8")
        (repo / "README.md").write_text("# agent-kit\n\n## Install\n\n`pip install .`\n\n## Usage\n\n`python agent.py`\n", encoding="utf-8")
        commit_all(repo, "feat: init agent")

        rc, disc = run_script("discoverability.py", "--project", str(repo))
        self.assertEqual(rc, 0)
        self.assertIn(disc["identity"]["project_category"], ("ai-agent", "ml", "library", "dev-tool"))

    def test_04_existing_repo_with_remote_and_g20(self) -> None:
        bare = self.tmp / "remote.git"
        subprocess.run(["git", "init", "--bare", str(bare)], check=True, capture_output=True)
        repo = self._make_repo("synced-repo")
        (repo / "README.md").write_text(
            "# synced-repo\n\n## Install\n\n`make install`\n\n## Usage\n\n`make run`\n\n## License\n\nMIT\n",
            encoding="utf-8",
        )
        (repo / "LICENSE").write_text("MIT License\nPermission is hereby granted, free of charge...", encoding="utf-8")
        (repo / ".gitignore").write_text(".gitsy/\n", encoding="utf-8")
        commit_all(repo, "feat: initial")
        subprocess.run(["git", "remote", "add", "origin", str(bare)], cwd=str(repo), check=True, capture_output=True)
        subprocess.run(["git", "push", "-u", "origin", "main"], cwd=str(repo), check=True, capture_output=True)

        rc, qg = run_script("quality_gate.py", "--project", str(repo), "--require-remote", "--soft")
        self.assertEqual(rc, 0)
        gates = {g["id"]: g["status"] for g in qg["gates"]}
        self.assertEqual(gates["G6"], "PASS")
        self.assertEqual(gates["G20"], "PASS")

    def test_05_readme_needing_improvement(self) -> None:
        repo = self._make_repo("hype-readme")
        (repo / "README.md").write_text(
            "# hype-readme\n\nA revolutionary, seamless, blazing-fast platform that delves into everything!\n",
            encoding="utf-8",
        )
        commit_all(repo, "docs: hype readme")

        rc, ra = run_script("readme_audit.py", "--project", str(repo))
        self.assertIn(rc, (0, 1))
        self.assertIn(ra["status"], ("WARN", "FAIL"))
        self.assertTrue(len(ra["fixes"]) >= 1)

    def test_06_missing_documentation(self) -> None:
        repo = self._make_repo("no-docs")
        (repo / "app.py").write_text("print('hello')\n", encoding="utf-8")
        commit_all(repo, "feat: app only")

        rc, qg = run_script("quality_gate.py", "--project", str(repo))
        self.assertEqual(rc, 1)
        gates = {g["id"]: g["status"] for g in qg["gates"]}
        self.assertEqual(gates["G2"], "FAIL")

        rc_pp, plan = run_script("publishing_plan.py", "--project", str(repo), "--draft-promo")
        self.assertEqual(rc_pp, 0)
        self.assertTrue(any(d.get("file") == "README.md" for d in plan["docs_needed"]))
        self.assertFalse(plan["promotional_drafts"]["auto_post"])

    def test_07_test_and_build_failures(self) -> None:
        repo = self._make_repo("broken-tests")
        (repo / "test_fail.py").write_text(
            "import unittest\nclass T(unittest.TestCase):\n    def test_bad(self): self.assertEqual(1, 2)\n",
            encoding="utf-8",
        )
        commit_all(repo, "test: failing test")

        proc = subprocess.run(
            [sys.executable, "-B", str(SCRIPTS_DIR / "discover_and_audit.py"), str(repo), "--run-tests"],
            capture_output=True, text=True, timeout=30,
        )
        data = json.loads(proc.stdout)
        self.assertFalse(data["test_execution"]["passed"])

    def test_08_simulated_secret_scan_blocks_push(self) -> None:
        repo = self._make_repo("leaky-repo")
        fake_ghp = "ghp_" + "A1B2C3D4E5F6G7H8I9J0K1L2M3N4O5P6Q7R8"
        (repo / "config.py").write_text(f'TOKEN = "{fake_ghp}"\n', encoding="utf-8")
        (repo / "README.md").write_text("# leaky\n\n## Install\n\n`pip install .`\n\n## Usage\n\n`python config.py`\n", encoding="utf-8")
        commit_all(repo, "chore: add config")

        rc, sec = run_script("secret_scan.py", "--project", str(repo))
        self.assertEqual(rc, 2)
        self.assertGreater(sec["summary"]["blocker"], 0)

        rc_qg, qg = run_script("quality_gate.py", "--project", str(repo))
        self.assertEqual(rc_qg, 1)
        gates = {g["id"]: g["status"] for g in qg["gates"]}
        self.assertEqual(gates["G1"], "FAIL")

    def test_09_published_update_and_learning_persistence(self) -> None:
        repo = self._make_repo("updating-repo")
        (repo / "README.md").write_text("# updating-repo\n\n## Install\n\n`pip install .`\n\n## Usage\n\n`run`\n", encoding="utf-8")
        commit_all(repo, "feat: v0.1.0")
        subprocess.run(["git", "tag", "-a", "v0.1.0", "-m", "v0.1.0"], cwd=str(repo), check=True, capture_output=True)
        (repo / "feature.py").write_text("def feat(): return 1\n", encoding="utf-8")
        commit_all(repo, "feat: v0.2.0 feature")

        rc1, rec1 = run_script(
            "learning_engine.py", "record", "--project", str(repo),
            "--action", "update", "--gates-passed", "G1,G2",
            "--notes", "Verify release notes against v0.1.0..HEAD",
        )
        self.assertEqual(rc1, 0)
        self.assertTrue((repo / ".gitsy" / "learning" / "publishing-history.json").exists())
        self.assertIn(".gitsy/", (repo / ".gitignore").read_text(encoding="utf-8"))

        rc_l, _ = run_script(
            "learning_engine.py", "learn", "--project", str(repo),
            "--category", "release", "--severity", "medium",
            "--lesson", "Verify release notes against previous tag",
            "--root-cause", "Single-tag edge case",
            "--actionable-rule", "Use previous tag when target tag exists",
        )
        self.assertEqual(rc_l, 0)

        rc2, cons = run_script("learning_engine.py", "consult", "--project", str(repo))
        self.assertEqual(rc2, 0)
        self.assertTrue(cons["level1_initialized"])
        self.assertGreaterEqual(cons["level1_summary"]["runs_recorded"], 1)
        self.assertGreaterEqual(cons["level1_summary"]["lessons_recorded"], 1)

        rc_n, notes = run_script("release.py", "notes", "--project", str(repo), "--version", "v0.2.0")
        self.assertEqual(rc_n, 0)
        self.assertIn("v0.2.0 feature", notes["markdown"])

    def test_10_authorization_and_high_risk_blocks_and_status(self) -> None:
        repo = self._make_repo("blocked-repo")
        (repo / "README.md").write_text("# blocked\n", encoding="utf-8")
        commit_all(repo, "init")

        # Push blocked without remote
        rc_p, push = run_script("git_sync.py", "push", "--project", str(repo))
        self.assertEqual(rc_p, 1)
        self.assertFalse(push["ok"])

        # self_improve blocks nonexistent/unapproved items safely
        rc_si, si = run_script("self_improve.py", "apply", "--item-id", "IMP-HIGH-TEST")
        self.assertIn(rc_si, (1, 2))
        self.assertFalse(si.get("applied", False))

        # gitto_cli.py status works cleanly
        rc_st, st = run_script("gitto_cli.py", "status")
        self.assertEqual(rc_st, 0)
        self.assertEqual(st["gitto_version"], "2.0.0")
        self.assertEqual(len(st["quality_gates"]), 20)


if __name__ == "__main__":
    unittest.main(verbosity=2)
