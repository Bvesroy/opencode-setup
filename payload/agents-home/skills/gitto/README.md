# GITTO 2.0 (`/gitto` — alias `/gitsy`)

[![selftest](https://github.com/Bvesroy/gitsy/actions/workflows/selftest.yml/badge.svg)](https://github.com/Bvesroy/gitsy/actions/workflows/selftest.yml)

> Universal GitHub publishing, repository engineering, discoverability intelligence, security auditing, visual presentation, release automation, and self-learning agent skill.

Gitto 2.0 takes any local software project and turns its GitHub repository into an honest, discoverable, security-verified open-source or private repository. It upgrades the 6-agent `/gitsy` 1.0 pipeline into a 10-role multi-agent architecture with a unified CLI dispatcher (`scripts/gitto_cli.py`), formal G1–G20 quality gates, discoverability intelligence, a presentation engine, ecosystem research, analytics tracking, and a two-level privacy-preserving self-learning system.

```bash
/gitto MyProject
/gitsy ~/Developer/MyProject   # backward-compatible alias
```

---

## Key Capabilities

1. **Project Discovery & Deep Inspection**
   - Automatically detects application types, languages, entry points, package managers, and executable build, test, and lint commands.
   - Executes real verification suites rather than guessing pass statuses.

2. **Security & Hygiene Hardening**
   - Redacts and detects exposed credentials, API keys, tokens, `.env` files, and database dumps in working trees and Git history (`secret_scan.py`).
   - Surgically merges stack-specific `.gitignore` rules without wiping existing custom patterns and ensures `.gitsy/` stays untracked (`ignorefix.py`).
   - Audits and strips self-introduced development-agent signatures while safeguarding legal copyrights and license headers (`branding_scan.py`).

3. **Discoverability Intelligence**
   - Extracts verified repository front-door metadata: owner-voice descriptions, up to 20 accurate GitHub topics, social preview alignment, and publishing plans (`discoverability.py`, `publishing_plan.py`, `references/discoverability-and-analytics.md`).

4. **Presentation Engine & Owner-Voice Documentation**
   - Crafts human-written `README.md` documents grounded in verified facts, adhering to the owner's stated voice while keeping commands, versions, and limitations plain (`readme_audit.py`, `presentation.py`, `render_template.py`, `references/presentation.md`).
   - Generates light/dark-safe SVG project logos, 1200x630 social preview cards, and architecture diagrams into `docs/assets/` (`capture_and_brand.py`), or probes and captures real UI/CLI output (`capture.py`).

5. **10-Role Multi-Agent Architecture**
   - Coordinates 10 specialized roles across 5 parallel execution waves with strict, disjoint file-ownership boundaries (`references/swarm-orchestration.md`):
     1. Project Discovery Engineer
     2. Software Architecture Auditor
     3. Security Researcher
     4. Documentation Engineer
     5. GitHub Discoverability Strategist
     6. Visual Presentation Engineer
     7. CI/CD & Release Engineer
     8. Open-Source Community Engineer
     9. Analytics & Learning Researcher
     10. Quality Assurance Engineer
   - Gracefully falls back to a deterministic sequential loop (`Role 1 → Role 3 → Role 2 → Role 6 → Role 4 → Role 8 → Role 5 → Role 7 → Role 10 → Role 9`) when subagents are unavailable.

6. **Ecosystem Research & Analytics**
   - Tracks OSS tooling discoveries and local availability (`ecosystem_research.py`, `learning/tool-discoveries.json`).
   - Captures baseline and follow-up repository analytics with mandatory confounder tags (`analytics.py`).

7. **Two-Level Self-Learning**
   - Runs an 8-step closed learning loop (`learning_engine.py`, `self_improve.py`, `references/self-learning.md`):
     - **Level 1 (Project-Local)**: `<project>/.gitsy/learning/` stores run outcomes, gate verdicts, and confounder-tagged metrics snapshots (gitignored).
     - **Level 2 (Global Skill)**: `learning/` stores schema-validated, sanitized patterns, knowledge base entries, and improvement logs stripped of secrets, PII, local paths, and private repo data.

8. **Safe GitHub Synchronization & Release Engineering**
   - Integrates with GitHub CLI (`gh`) with explicit visibility guards (`private` by default), zero force-push paths, and automatic pre-push secret re-scanning (`gh_repo.py`, `git_sync.py`).
   - Cuts versioned releases with conventional release notes, `.tar.gz` and `.zip` archives, and `SHA256SUMS.txt` checksum manifests (`release.py`).

9. **Formal G1–G20 Quality Gates**
   Every gate evaluates to `PASS`, `WARN`, `FAIL`, or `NOT_APPLICABLE` (`quality_gate.py`):
   - **G1**: No publishable secrets or keys (critical)
   - **G2**: README exists and is substantive (critical)
   - **G3**: No unresolved template placeholders (critical)
   - **G4**: No broken local links or images (critical)
   - **G5**: README claims are backed by evidence (critical)
   - **G6**: Repository connected and pushed (critical when `--require-remote`)
   - **G7**: License present and consistent (critical when `--require-license`)
   - **G8**: No development-agent branding in the README (critical)
   - **G9**: Discoverability metadata
   - **G10**: README experience
   - **G11**: Visual integrity (critical)
   - **G12**: Developer experience
   - **G13**: Community readiness
   - **G14**: CI/CD reliability
   - **G15**: Release integrity (critical)
   - **G16**: Learning integrity
   - **G17**: Privacy (critical)
   - **G18**: Maintainability
   - **G19**: Promotion integrity (critical)
   - **G20**: Remote verification (critical when `--require-remote`)

---

## Commands & Default Projects Root

All 10 commands route through `python3 -B scripts/run.py gitto_cli.py <subcommand>`:

| Command | Action |
| :--- | :--- |
| `/gitto <project>` (`/gitsy <project>`) | Full end-to-end orchestration pipeline (`run`) |
| `/gitto audit <project>` | Read-only discovery, security, discoverability, docs & G1–G20 gate (`audit`) |
| `/gitto optimize <project>` | Safe `.gitignore` hardening, branding, discoverability & local learning (`optimize`) |
| `/gitto publish <project>` | G1–G20 quality gate + publishing plan (`publish`) |
| `/gitto release <project>` | Release version plan & conventional release notes (`release`) |
| `/gitto analytics <project>` | Project metrics, git status, gate summary & learning history (`analytics`) |
| `/gitto learn <project>` | Inspect or record sanitized learning state (`learn`) |
| `/gitto improve` | Inspect pending and completed skill improvements (`improve`) |
| `/gitto status` | Report Gitto 2.0.0 status, `DEFAULT_PROJECTS_ROOT`, G1–G20, OSS tools & backlog (`status`) |
| `/gitto verify <project>` | Run `quality_gate.py` + `link_check.py` + `git_sync.py verify` (`verify`) |

### Default Projects Root
When a bare project name is passed (e.g., `/gitto SnapText`) and not found in the current working directory, or when the project path is omitted, Gitto resolves against:

```text
__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects
```

Override via `GITTO_PROJECTS_ROOT` or `GITSY_PROJECTS_ROOT`.

---

## Directory Architecture

```text
gitsy/
├── SKILL.md                                   # Gitto 2.0 Agent Skill specification
├── README.md                                  # Architecture, commands & usage guide
├── LICENSE                                    # MIT License
├── install/                                   # Cross-agent installers
│   ├── install.sh                             # Multi-platform installer
│   ├── claude-code/install.sh
│   ├── gemini-cli/install.sh
│   ├── opencode/install.sh
│   ├── qwen-code/install.sh
│   ├── kilo-code/install.sh
│   └── generic/install.sh
├── adapters/                                  # Platform slash-command adapters
│   ├── claude-code/
│   ├── gemini-cli/
│   ├── opencode/
│   ├── qwen-code/
│   ├── kilo-code/
│   └── generic/
├── scripts/                                   # Zero-dependency Python 3 tools
│   ├── run.py                                 # Sandboxed runner (prevents .pyc pollution)
│   ├── _bootstrap.py                          # Cache redirection & import shim
│   ├── gitto_cli.py                           # Unified 10-command CLI dispatcher
│   ├── lib/gitsy_common.py                    # Process, path resolution, security & FS primitives
│   ├── detect_environment.py                  # CLI & toolchain environment detector
│   ├── project_scan.py                        # Deep manifest and command discovery
│   ├── prepare.py                             # One-pass read-only audit runner
│   ├── secret_scan.py                         # Secret scanner & redaction engine
│   ├── branding_scan.py                       # Watermark auditor & stripper
│   ├── ignorefix.py                           # Surgical .gitignore merger
│   ├── link_check.py                          # Dead link, anchor, and image validator
│   ├── license.py                             # SPDX license detector & applier
│   ├── render_template.py                     # Fact-driven template renderer
│   ├── readme_audit.py                        # README quality & structure auditor
│   ├── discoverability.py                     # Front-door metadata & topic analyzer
│   ├── presentation.py                        # Presentation & owner-voice engine
│   ├── publishing_plan.py                     # Intelligent publishing & promo planner
│   ├── ecosystem_research.py                  # OSS tool discovery & availability checker
│   ├── analytics.py                           # Repository metrics & confounder tracker
│   ├── learning_engine.py                     # Level 1/Level 2 learning manager
│   ├── self_improve.py                        # Improvement backlog & log manager
│   ├── capture.py                             # Real UI screenshot & CLI probe
│   ├── capture_and_brand.py                   # SVG architecture & visual branding generator
│   ├── gh_repo.py                             # GitHub CLI repository manager
│   ├── git_sync.py                            # Safe Git tracking, commit & push engine
│   ├── ci_plan.py                             # Verified GitHub Actions workflow generator
│   ├── release.py                             # Conventional release packager & checksums
│   └── quality_gate.py                        # Formal G1–G20 quality gate evaluator
├── learning/                                  # Global Level 2 sanitized learning store
│   ├── README.md
│   ├── knowledge-base.json
│   ├── patterns.json
│   ├── experiments.json
│   ├── tool-discoveries.json
│   ├── improvement-log.md
│   ├── lessons.md
│   └── schemas/
├── templates/                                 # Grounded templates & community health files
│   ├── README.template.md
│   ├── CHANGELOG.md
│   ├── CONTRIBUTING.md
│   ├── SECURITY.md
│   ├── CODE_OF_CONDUCT.md
│   ├── CITATION.cff
│   ├── FINAL_REPORT.template.md
│   └── github/
├── references/                                # Architectural guides & checklists
│   ├── compatibility-matrix.md
│   ├── compatibility.md
│   ├── discoverability-and-analytics.md
│   ├── github-workflows.md
│   ├── presentation-guidelines.md
│   ├── presentation.md
│   ├── release-guidelines.md
│   ├── security-checklist.md
│   ├── security.md
│   ├── self-learning.md
│   ├── swarm-orchestration.md
│   └── workflow.md
└── tests/                                     # Automated test suites
    ├── selftest.py                            # Safety property regression tests
    └── test_gitsy_e2e.py                      # Full end-to-end integration lifecycle test
```

---

## Installation

Install globally across all supported AI coding agents:

```bash
bash install/install.sh --target all --scope global
```

Or for a specific platform:

```bash
bash install/claude-code/install.sh --scope global
bash install/gemini-cli/install.sh --scope global
bash install/opencode/install.sh --scope global
bash install/qwen-code/install.sh --scope global
bash install/kilo-code/install.sh --scope global
```

---

## Usage

Inside any supported AI coding agent:

```text
/gitto MyProject
/gitto audit ~/Developer/MyProject
/gitsy ~/Developer/MyProject
```

Or run the unified CLI dispatcher directly from terminal:

```bash
python3 -B scripts/run.py gitto_cli.py status
python3 -B scripts/run.py gitto_cli.py audit --project ~/Developer/MyProject
```

---

## Running the Test Suites

```bash
python3 tests/selftest.py
python3 tests/test_gitsy_e2e.py
```

---

## Branding Assets

The repository carries the four SVG assets `capture_and_brand.py` generated (`logo.svg`, `social-preview.svg`, `architecture.svg`, `cli-demo.svg` in `docs/assets/`):

![GITTO architecture overview](docs/assets/architecture.svg)

![GITTO social preview](docs/assets/social-preview.svg)

---

## License

Released under the [MIT License](LICENSE). Standard library Python 3 only; no external package dependencies required.
