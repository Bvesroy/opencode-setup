# Multi-Agent Swarm Orchestration & Scoped Ownership

When running Gitto (`gitto` / `gitsy`) on an agent platform with subagent support (`invoke_subagent`, Claude Code subagents, Qwen Code SubAgents, or Kilo Code `subtask: true`), coordinate parallel workers using strict file-ownership boundaries so two agents never write to the same file concurrently.

## 10-Role Multi-Agent Architecture

| # | Role | Responsibility | Read Scope | Exclusive Write Scope |
| :- | :--- | :--- | :--- | :--- |
| **1** | **Project Discovery Engineer** | Runs `detect_environment.py`, `project_scan.py --deep`, and `prepare.py`; inspects entry points, manifests, and build/test toolchains | Entire project (read-only) | `/tmp/gitsy_audit.json`, `.gitsy/prepare.json` |
| **2** | **Software Architecture Auditor** | Maps module boundaries, dependency graphs, runtime constraints, and architectural truths; verifies claims against source | Entire project + `/tmp/gitsy_audit.json` | `/tmp/gitsy_architecture.json` |
| **3** | **Security Researcher** | Runs `secret_scan.py --history`, `ignorefix.py`, and `branding_scan.py`; audits `.env`, keys, dumps, and AI watermarks | Entire project + `.git` | `.gitignore`, `/tmp/gitsy_security.json`, `/tmp/gitsy_watermarks.json` |
| **4** | **Documentation Engineer** | Authors `README.md`, `CHANGELOG.md`, `CITATION.cff`, `.env.example`, and `.gitattributes` grounded in verified code facts and owner voice | `/tmp/gitsy_audit.json`, `/tmp/gitsy_architecture.json`, source files | `README.md`, `CHANGELOG.md`, `CITATION.cff`, `.env.example`, `.gitattributes` |
| **5** | **GitHub Discoverability Strategist** | Crafts repository front-door metadata: owner-voice description, ≤20 accurate topics, social preview alignment, and discoverability checklist | `/tmp/gitsy_audit.json`, `README.md` | `/tmp/gitsy_discoverability.json` (applied via `gh_repo.py`) |
| **6** | **Visual Presentation Engineer** | Runs `capture.py` and `capture_and_brand.py` to produce real UI/CLI captures or light/dark-safe SVG architecture/logo/social assets | `/tmp/gitsy_audit.json`, `/tmp/gitsy_architecture.json` | `docs/assets/*` |
| **7** | **CI/CD & Release Engineer** | Runs `ci_plan.py`, `gh_repo.py`, `git_sync.py`, and `release.py`; builds/verifies workflows, stages commits, and packages checksummed releases | All verified project files | `.github/workflows/*`, `.git/*`, `dist/*`, `RELEASE_NOTES.md` (runs after Roles 3, 4, 6, 8 finish) |
| **8** | **Open-Source Community Engineer** | Authors `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `SUPPORT.md`, `.github/ISSUE_TEMPLATE/*`, `PULL_REQUEST_TEMPLATE.md`, and `dependabot.yml` | `/tmp/gitsy_audit.json`, existing repo metadata | `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `SUPPORT.md`, `.github/ISSUE_TEMPLATE/*`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/dependabot.yml` |
| **9** | **Analytics & Learning Researcher** | Captures baseline GitHub metrics with confounder tags; logs Level 1 learning (`<project>/.gitsy/learning/`); sanitizes & promotes verified patterns to Level 2 (`learning/`) | `/tmp/gitsy_*.json`, GitHub metrics, `learning/` | `<project>/.gitsy/learning/*`, `learning/*` |
| **10** | **Quality Assurance Engineer** | Runs `link_check.py`, `quality_gate.py`, and `git_sync.py verify`; evaluates all 20 gates (G1–G20), performs clean-clone verification, and compiles the Final Report | Entire project + `/tmp/gitsy_*.json` | `/tmp/gitsy_verification.json`, final execution report |

## Parallel Execution Waves

1. **Wave 1 (Discovery & Security)**: Role 1 (Project Discovery Engineer) + Role 3 (Security Researcher) run in parallel.
2. **Wave 2 (Architecture & Presentation Prep)**: Role 2 (Software Architecture Auditor) inspects the codebase using Role 1's output.
3. **Wave 3 (Content, Visuals & Community)**: Role 4 (Documentation Engineer), Role 6 (Visual Presentation Engineer), Role 8 (Open-Source Community Engineer), and Role 5 (GitHub Discoverability Strategist) run concurrently with disjoint write scopes.
4. **Wave 4 (CI/CD, Sync & Release)**: Role 7 (CI/CD & Release Engineer) runs after Waves 1–3 complete and security gates are clean.
5. **Wave 5 (Verification & Learning)**: Role 10 (Quality Assurance Engineer) evaluates G1–G20 and clean-clone tests, and Role 9 (Analytics & Learning Researcher) records Level 1 metrics/learning and promotes sanitized Level 2 findings.

## Sequential Fallback

If subagents are unavailable in the active runtime, execute the 10 roles sequentially in a single agent loop:

**Role 1 → Role 3 → Role 2 → Role 6 → Role 4 → Role 8 → Role 5 → Role 7 → Role 10 → Role 9**
