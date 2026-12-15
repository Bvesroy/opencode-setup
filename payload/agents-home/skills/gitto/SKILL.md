---
name: gitto
description: Universal GitHub publishing, repository engineering, security auditing, discoverability intelligence, visual presentation, release automation, and privacy-preserving self-learning skill (Gitto 2.0, backward-compatible with /gitsy). Takes any local software project and publishes or updates its GitHub repository as an honest, trustworthy, security-verified presentation of the actual software. Covers discovery, secret scanning, surgical gitignore hardening, AI watermark audit, owner-voice documentation engineering, real UI/CLI & SVG architecture cards, GitHub Actions CI, conventional releases with SHA-256 checksums, formal G1-G20 quality gates, and 2-level self-learning. Operates via 10-role multi-agent swarm coordination or sequential fallback.
license: MIT
allowed-tools: execute_bash view_file write_to_file invoke_subagent
allowedTools:
  - execute_bash
  - run_shell_command
  - bash
  - view_file
  - read_file
  - write_to_file
  - write_file
  - invoke_subagent
compatibility: OpenCode, Claude Code, Gemini CLI, Qwen Code, Kilo Code, Antigravity, Cursor, Codex CLI, and any Agent Skills (.agents/skills) compatible agent.
metadata:
  version: 2.0.0
  command: /gitto <project-location>
  aliases: /gitsy
  category: github-publishing
  default_projects_root: "__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects"
---

# GITTO 2.0 (`/gitto` — alias `/gitsy`)

Gitto 2.0 turns any local software project into an honest, discoverable, security-verified GitHub repository: real screenshots and light/dark-safe SVG architecture cards, a README written in the owner's voice and grounded in inspected code, zero leaked credentials, surgical `.gitignore` rules, checksummed releases, formal G1–G20 quality gates, and a two-level privacy-preserving self-learning loop.

```text
/gitto MyProject
/gitsy ~/Developer/MyProject   # backward-compatible alias
```

The project is the client. Publish what it actually does, never what it could have done.

---

## The Core Rule That Outranks Everything

**Never state a fact about the software that you did not verify.**

Every claim in a README, badge, release note, architecture diagram, or commit message must be backed by inspected source code or executed verification: a test that passed, a command whose output you saw, a file you opened, or an API response you fetched. If you could not verify it, write that down in the final report and in the README's limitations — do not smooth it over with confident marketing prose.

- **No invented features, platforms, benchmarks, download counts, contributors, or "production ready" claims.**
- **No badge that is not backed by a real file or a workflow that has really run.**
- **No screenshot that is not a capture of the real application.**
- **No release artifact you did not build and verify the size and checksum of.**
- **"I could not verify this" is a complete, acceptable, and required sentence when unverified.**

---

## Commands & Unified CLI Dispatcher

All 10 commands map directly to `python3 -B scripts/run.py gitto_cli.py <subcommand> ...`. `/gitsy <project>` is preserved as a backward-compatible alias for `/gitto <project>`.

| Command | CLI Mapping | Purpose |
| :--- | :--- | :--- |
| `/gitto <project>` (or `/gitsy <project>`) | `python3 -B scripts/run.py gitto_cli.py run --project "<project>"` | Full end-to-end orchestration pipeline (audit, publishing plan, verify) |
| `/gitto audit <project>` | `python3 -B scripts/run.py gitto_cli.py audit --project "<project>"` | Read-only discovery, security, discoverability, README, presentation & G1–G20 gate |
| `/gitto optimize <project>` | `python3 -B scripts/run.py gitto_cli.py optimize --project "<project>"` | Safe `.gitignore` hardening, branding scan, discoverability & local learning update |
| `/gitto publish <project>` | `python3 -B scripts/run.py gitto_cli.py publish --project "<project>"` | G1–G20 quality gate + intelligent publishing plan (supports `--draft-promo`) |
| `/gitto release <project>` | `python3 -B scripts/run.py gitto_cli.py release --project "<project>"` | Release version plan & conventional release notes (supports `--version`, `--bump`) |
| `/gitto analytics <project>` | `python3 -B scripts/run.py gitto_cli.py analytics --project "<project>"` | Project metrics, git status, gate summary & `.gitsy/learning/metrics-history.json` |
| `/gitto learn <project>` | `python3 -B scripts/run.py gitto_cli.py learn --project "<project>"` | Inspect or record (`--record`) sanitized Level 1/Level 2 learning state |
| `/gitto improve` | `python3 -B scripts/run.py gitto_cli.py improve` | Inspect pending/completed skill improvements and `learning/improvement-log.md` |
| `/gitto status` | `python3 -B scripts/run.py gitto_cli.py status` | Report Gitto 2.0.0 status, `DEFAULT_PROJECTS_ROOT`, G1–G20 definitions, OSS tools & backlog |
| `/gitto verify <project>` | `python3 -B scripts/run.py gitto_cli.py verify --project "<project>"` | Run `quality_gate.py` + `link_check.py` + `git_sync.py verify` |

Common optional flags supported by `gitto_cli.py` subcommands: `--out <path>`, `--soft`, `--dry-run` (`run`, `optimize`), `--draft-promo` (`run`, `publish`), `--require-remote`, and `--require-license` (`run`, `audit`, `publish`, `verify`).

---

## Default Project Folder Resolution

Project path resolution is implemented in `resolve_project_path()` (`scripts/lib/gitsy_common.py`):

- **Default projects root**: `__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects` (overridable via `GITTO_PROJECTS_ROOT` or `GITSY_PROJECTS_ROOT`).
- **Omitted / empty project**: Resolves to the default projects root.
- **Absolute, `~`, `.`, or existing path**: Expanded and resolved directly.
- **Bare project name** (e.g., `/gitto SnapText`): Checks `<cwd>/<name>` first, then `<default_projects_root>/<name>`.

---

## Authorization & Privacy Rules

Proceed autonomously for all local inspection, static analysis, secret scanning, `.gitignore` hardening, documentation drafting, visual diagram generation, local staging, and local commits. **Pause and obtain explicit user authorization before:**

1. **Publishing a brand-new public repository** when public/private visibility has not been specified (default to `private` until confirmed).
2. **Changing an existing repository's visibility** (especially private to public).
3. **Force-pushing** (`git push --force` or `--force-with-lease`) or rewriting published Git history. The tool contains zero force-push paths by design.
4. **Deleting existing branches, tags, releases, or user data.**
5. **Modifying an existing software license.**
6. **Uploading or pushing any file flagged with high-severity or blocker secrets or private keys.**
7. **Executing paid cloud or third-party operations**, or posting promotional content externally (`auto_post` is forbidden).

### Privacy Rules (Gates G17 & G20)
- **Local state**: `<project>/.gitsy/` MUST be gitignored and never tracked in Git (Gate G17).
- **Global learning sanitization**: Level 2 files (`learning/**`) MUST NOT contain secrets, credentials, PII (names, emails, handles), local filesystem paths (`/Users/...`, `/home/...`), private repository names/URLs, or unverified claims (Gate G20).

---

## Script Execution Engine & JSON Interface

All scripts in `scripts/` use Python 3 standard library only (no external dependencies) and are executed via `scripts/run.py` so no `.pyc` files pollute the skill directory:

```bash
python3 -B scripts/run.py <script>.py --project /path/to/project [options]
```

### Standard Output & Exit Code Contract
Every script prints structured JSON on **stdout**:
- `0` — Clean / success.
- `1` — Actionable findings (e.g., gate failure, links to fix, watermarks to review).
- `2` — Blocked or usage error (e.g., live credential detected, required argument missing).

A failure object always carries `"error"`. Usage errors carry `"code": "usage"`. `--help` prints human-readable text and exits `0`.

---

## 10-Role Multi-Agent Architecture

When running on platforms that support subagents (`invoke_subagent`, Claude Code subagents, Qwen Code subagents, or Kilo Code `subtask: true`), delegate non-conflicting phases across 10 specialized roles with strict disjoint write scopes (`references/swarm-orchestration.md`):

| # | Role | Responsibility | Read Scope | Exclusive Write Scope |
| :- | :--- | :--- | :--- | :--- |
| **1** | **Project Discovery Engineer** | Runs `detect_environment.py`, `project_scan.py --deep`, and `prepare.py`; inspects entry points, manifests, and toolchains | Entire project (read-only) | `/tmp/gitsy_audit.json`, `.gitsy/prepare.json` |
| **2** | **Software Architecture Auditor** | Maps module boundaries, dependency graphs, runtime constraints, and architectural truths; verifies claims against source | Entire project + `/tmp/gitsy_audit.json` | `/tmp/gitsy_architecture.json` |
| **3** | **Security Researcher** | Runs `secret_scan.py --history`, `ignorefix.py`, and `branding_scan.py`; audits `.env`, keys, dumps, and AI watermarks | Entire project + `.git` | `.gitignore`, `/tmp/gitsy_security.json`, `/tmp/gitsy_watermarks.json` |
| **4** | **Documentation Engineer** | Authors `README.md`, `CHANGELOG.md`, `CITATION.cff`, `.env.example`, and `.gitattributes` grounded in verified code facts and owner voice | `/tmp/gitsy_audit.json`, `/tmp/gitsy_architecture.json`, source files | `README.md`, `CHANGELOG.md`, `CITATION.cff`, `.env.example`, `.gitattributes` |
| **5** | **GitHub Discoverability Strategist** | Crafts repository front-door metadata: owner-voice description, ≤20 accurate topics, social preview alignment, and discoverability checklist | `/tmp/gitsy_audit.json`, `README.md` | `/tmp/gitsy_discoverability.json` (applied via `gh_repo.py`) |
| **6** | **Visual Presentation Engineer** | Runs `capture.py` and `capture_and_brand.py` to produce real UI/CLI captures or light/dark-safe SVG architecture/logo/social assets | `/tmp/gitsy_audit.json`, `/tmp/gitsy_architecture.json` | `docs/assets/*` |
| **7** | **CI/CD & Release Engineer** | Runs `ci_plan.py`, `gh_repo.py`, `git_sync.py`, and `release.py`; builds/verifies workflows, stages commits, and packages checksummed releases | All verified project files | `.github/workflows/*`, `.git/*`, `dist/*`, `RELEASE_NOTES.md` (runs after Roles 3, 4, 6, 8 finish) |
| **8** | **Open-Source Community Engineer** | Authors `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `SUPPORT.md`, `.github/ISSUE_TEMPLATE/*`, `PULL_REQUEST_TEMPLATE.md`, and `dependabot.yml` | `/tmp/gitsy_audit.json`, existing repo metadata | `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `SUPPORT.md`, `.github/ISSUE_TEMPLATE/*`, `.github/PULL_REQUEST_TEMPLATE.md`, `.github/dependabot.yml` |
| **9** | **Analytics & Learning Researcher** | Captures baseline GitHub metrics with confounder tags; logs Level 1 learning (`<project>/.gitsy/learning/`); sanitizes & promotes verified patterns to Level 2 (`learning/`) | `/tmp/gitsy_*.json`, GitHub metrics, `learning/` | `<project>/.gitsy/learning/*`, `learning/*` |
| **10** | **Quality Assurance Engineer** | Runs `link_check.py`, `quality_gate.py`, and `git_sync.py verify`; evaluates all 20 gates (G1–G20), performs clean-clone verification, and compiles the Final Report | Entire project + `/tmp/gitsy_*.json` | `/tmp/gitsy_verification.json`, final execution report |

### Sequential Fallback
If subagents are unavailable in the active runtime, execute the 10 roles sequentially in a single agent loop:

**Role 1 → Role 3 → Role 2 → Role 6 → Role 4 → Role 8 → Role 5 → Role 7 → Role 10 → Role 9**

---

## Complete End-to-End Workflow (Phases A–H)

### Phase A: Environment & Project Discovery
Inspect available CLIs and discover the target project's languages, frameworks, entry points, package managers, and build/test commands:

```bash
python3 -B scripts/run.py detect_environment.py --json
python3 -B scripts/run.py project_scan.py --project "$P" --deep
```

Execute discovered build, lint, and test commands if the required toolchain is installed. Record pre-existing test/build limitations honestly.

### Phase B: One-Pass Read-Only Audit
Before modifying any files, execute the read-only preview:

```bash
python3 -B scripts/run.py prepare.py --project "$P" --history --out .gitsy/prepare.json
```

### Phase C: Security Hygiene & AI Watermark Cleanup
1. **Secret Scanning & `.gitignore` Hardening**:
   ```bash
   python3 -B scripts/run.py secret_scan.py --project "$P" --history
   python3 -B scripts/run.py ignorefix.py --project "$P" --write
   ```
   If `secret_scan.py` reports blocker credentials (live tokens, AWS/Stripe keys, `.env`, private keys), halt upload of those files immediately. Ensure `.gitignore` excludes sensitive files and `.gitsy/` without over-broad rules.
2. **AI Watermark & Branding Audit**:
   ```bash
   python3 -B scripts/run.py branding_scan.py --project "$P" --strip --write
   ```
   Strips self-introduced agent signatures while preserving legal copyrights, licenses, and implementation comments. Never insert "100% human-written" claims.

### Phase D: Repository, Front Door & Remote Synchronization
Verify GitHub CLI authentication and inspect or create the repository:

```bash
python3 -B scripts/run.py gh_repo.py inspect --project "$P"
python3 -B scripts/run.py git_sync.py init --project "$P"
python3 -B scripts/run.py gh_repo.py create --project "$P" --name NAME --visibility private --description "..." --add-remote
```

**Visibility is an explicit decision.** If visibility was not specified, default to `private` or prompt the user. Stage verified files and commit with Conventional Commits:

```bash
python3 -B scripts/run.py git_sync.py stage --project "$P" --paths README.md docs/ .gitignore
python3 -B scripts/run.py git_sync.py commit --project "$P" --message "docs: prepare verified documentation and repository assets"
python3 -B scripts/run.py git_sync.py push --project "$P" --expect-visibility private
```

`git_sync.py push` automatically re-runs secret scanning before pushing, refuses visibility mismatches, and has no force-push option.

### Phase E: Professional Documentation & Community Health
Author an accurate, human-sounding `README.md` grounded in inspected code facts:
- Open with what the project does and who it is for in plain language.
- Show working examples and verified commands.
- State limitations plainly and eliminate AI marketing cliches (*"revolutionary"*, *"seamless"*, *"delve"*, *"tapestry"*).
- **Owner-voice rule**: Write in the owner's voice, not a template's — when their stated style is sarcastic or uses emoji, it belongs in the opening, the repository description, and the release notes. `references/presentation.md` (*Voice*) sets the limits: facts, version numbers, commands, and limitations stay plain, and emoji never sit inside commands, paths, or `alt` attributes.

Render templates safely without leftover placeholders and validate links:

```bash
python3 -B scripts/run.py render_template.py --template ./templates/references/README.md --values .gitsy/readme-facts.json --out "$P/README.md" --if-exists skip
python3 -B scripts/run.py link_check.py --project "$P"
```

Add `LICENSE`, `CHANGELOG.md`, `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `SUPPORT.md`, `CITATION.cff`, `.env.example`, `.gitattributes`, and `.github/` templates where appropriate.

### Phase F: Visual Presentation & Architecture Assets
Capture real application UI or render light/dark-safe SVG architecture cards into `docs/assets/`:

```bash
python3 -B scripts/run.py capture_and_brand.py --project "$P" --audit-json /tmp/gitsy_audit.json
python3 -B scripts/run.py capture.py --project "$P" --probe
```

If a screenshot tool (e.g., Playwright) is unavailable, report that screenshots are missing and provide the shot list — never substitute stock images or fake mockups.

### Phase G: CI Workflows & Release Packaging
1. **GitHub Actions CI**:
   ```bash
   python3 -B scripts/run.py ci_plan.py plan --project "$P"
   python3 -B scripts/run.py ci_plan.py write --project "$P"
   ```
   Only generates workflows for commands that actually exist, using minimal read-only permissions (`permissions: contents: read`).
2. **Release Management**:
   ```bash
   python3 -B scripts/run.py release.py plan --project "$P"
   python3 -B scripts/run.py release.py notes --project "$P" --version 1.0.0 --write RELEASE_NOTES.md
   python3 -B scripts/run.py release.py package --project "$P" --version 1.0.0 --out dist
   python3 -B scripts/run.py release.py publish --project "$P" --version 1.0.0 --artifacts "dist/*"
   ```
   Computes `SHA256SUMS.txt`, groups notes by Conventional Commit types, and attaches distribution archives.

### Phase H: Formal G1–G20 Quality Gates & Final Report
Run the quality gate engine and remote verification:

```bash
python3 -B scripts/run.py quality_gate.py --project "$P" --require-license --require-remote
python3 -B scripts/run.py git_sync.py verify --project "$P"
```

Every gate in `quality_gate.py` returns one of `PASS`, `WARN`, `FAIL`, or `NOT_APPLICABLE`:

| Gate | Name | Critical | Criteria |
| :--- | :--- | :--- | :--- |
| **G1** | No publishable secrets or keys | Yes | No blocker secrets/keys in tracked or publishable files (gitignored local `.env` allowed) |
| **G2** | README exists and is substantive | Yes | README ≥ 900 bytes with install/usage sections and no placeholders |
| **G3** | No unresolved template placeholders | Yes | No unresolved `{{PLACEHOLDER}}` tokens in published markdown docs |
| **G4** | No broken local links or images | Yes | All local links and images in docs resolve cleanly |
| **G5** | README claims are backed by evidence | Yes | No unverifiable badges, missing workflow badges, or unqualified superlatives |
| **G6** | Repository connected and pushed | Yes | Git remote is connected and local `HEAD` matches remote when `--require-remote` is set |
| **G7** | License present and consistent | Yes | `LICENSE` file exists and matches declared license across project manifests |
| **G8** | No development-agent branding in the README | Yes | No self-introduced AI/agent branding signatures in README |
| **G9** | Discoverability metadata | No | Project description, topics/keywords, and repository identity are present |
| **G10** | README experience | No | README structure, voice, and command examples match project type |
| **G11** | Visual integrity | Yes | Referenced visual assets exist on disk, have alt text, and are not fake badges/screenshots |
| **G12** | Developer experience | No | Documented install and usage commands correspond to real files/scripts in the repo |
| **G13** | Community readiness | No | Community health files (`CONTRIBUTING`, `SECURITY`, issue/PR templates) fit project scope |
| **G14** | CI/CD reliability | No | GitHub Actions workflows are valid and match detected project stack |
| **G15** | Release integrity | Yes | Release version, notes, and `SHA256SUMS` checksums verify cleanly when releases exist |
| **G16** | Learning integrity | No | Learning JSON records validate against schemas and are evidence-based |
| **G17** | Privacy | Yes | `.gitsy/` is gitignored and untracked; learning records contain no credentials or private paths |
| **G18** | Maintainability | No | Project includes tests and documentation for scripts and integrations |
| **G19** | Promotion integrity | Yes | No spam, deceptive claims, or `auto_post=true` in promotional artifacts |
| **G20** | Remote verification | Yes | Remote repository state matches local `HEAD` when `--require-remote` is set (`NOT_APPLICABLE` otherwise) |

Compile the final user report following `templates/FINAL_REPORT.template.md` with explicit `PASS`, `WARN`, `FAIL`, or `NOT_APPLICABLE` statuses.

---

## 8-Step Self-Learning Cycle

Gitto improves across runs via a two-level, privacy-preserving self-learning system (`references/self-learning.md`):

- **Level 1 (Project-Local)**: `<project>/.gitsy/learning/` (`project-profile.json`, `publishing-history.json`, `metrics-history.json`, local `experiments.json`, `lessons.json`). Must remain gitignored.
- **Level 2 (Global Skill)**: `learning/` (`knowledge-base.json`, `patterns.json`, `experiments.json`, `tool-discoveries.json`, `improvement-log.md`, `lessons.md`, `schemas/*.schema.json`). Strictly sanitized of secrets, PII, local paths, and private repo data.

1. **Observe** — Collect factual signals during discovery, security scanning, build/test execution, and GitHub inspection.
2. **Record (Level 1)** — Append run outcome, G1–G20 gate statuses, and confounder-tagged metrics snapshots to `<project>/.gitsy/learning/`.
3. **Hypothesize** — Form a falsifiable hypothesis when a friction point, documentation gap, or discoverability opportunity is observed.
4. **Experiment** — Log hypothesis, target metric, baseline value, and active confounders in `experiments.json` before applying changes.
5. **Measure** — Re-inspect after a meaningful observation window (minimum 14 days for engagement/traffic metrics).
6. **Evaluate Causation** — Apply correlation-vs-causation guards (single-change isolation, confounder tagging, minimum sample/window, confidence tiers, fact-first override).
7. **Sanitize & Promote (Level 2)** — Strip all project-identifying data, validate against `learning/schemas/*.schema.json`, and update `learning/`.
8. **Enforce & Log** — Incorporate verified rules into scripts, references, or quality gates and record the evolution in `learning/improvement-log.md`.
