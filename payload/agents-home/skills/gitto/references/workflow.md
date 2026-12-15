# Gitto 2.0 Workflow Reference

Phase-by-phase detail: what to run, what to decide, how the 20 quality gates (G1–G20) are evaluated, and how the 8-step learning cycle closes the loop.

---

## Phase A — Discover

```bash
python3 scripts/run.py detect_environment.py --json
python3 scripts/run.py project_scan.py --project "$P" --deep
```

Reads the project and reports, from files on disk only:

| Field | Use |
|---|---|
| `project.app_type` | drives capture strategy, release recipe, CI matrix |
| `languages` | drives toolchain and badge choices |
| `entry_points` | tells you what the program actually starts doing |
| `commands.*` | the exact install/build/test/lint commands to publish |
| `git` | whether it is a repo, remote, branch, tags, dirty state |
| `documentation` | what already exists and must be respected |
| `assets` | images you may reuse instead of capturing |
| `big_files` | candidates to move to a release instead of the tree |

**Read the source.** For a project under a few dozen files, open the main module
and the tests. You need to know what the program does before you can describe it
honestly. Filenames lie; `utils.py` is not a feature.

Monorepos: `monorepo: true` means several projects share one repository. Pick the
one the user pointed at, and say in the README which package the docs describe.

---

## Phase B — Project Audit

```bash
python3 scripts/run.py prepare.py --project "$P" --history --out .gitsy/prepare.json
```

What it looks for without modifying any files:

- no version anywhere (releases need one)
- no documentation at all
- empty project
- large files that belong in a release
- no CI
- documented commands whose tool is not installed here (reported, not "fixed")

**Never claim to have fixed what you only identified.** If `cargo build` fails
because cargo is missing, the report says "could not verify the build: cargo is
not installed" — it does not say "build passes".

---

## Phase C — Security & Hygiene

```bash
python3 scripts/run.py secret_scan.py --project "$P" --history
python3 scripts/run.py ignorefix.py --project "$P" --write
python3 scripts/run.py branding_scan.py --project "$P" --strip --write
```

Findings are redacted by design: you get `sk_liv…[41 chars, redacted]` and a
`file:line`. Open the file yourself if you need to understand the context — but
never copy the value into a commit message, an issue, or your report.

Severity handling:

| Severity | Meaning | Action |
|---|---|---|
| `blocker` | publishable secret, private key, `.env` | stop; rotate, remove, re-scan |
| `high` | hardcoded credential, history leak | resolve before publishing |
| `medium` | tracked junk, gitignore gaps, dumps | fix or justify |
| `low`/`info` | OS junk, possible false positives | mention only |

Fixing `.gitignore` is safe and automatic (`ignorefix.py` merges, never
replaces). Removing already-tracked files needs `git rm --cached` and a commit —
do it, it is reversible.

**A leaked secret needs rotation, not deletion.** Say this plainly. Purging
history (`git filter-repo`) rewrites every commit hash, breaks forks and clones,
and needs explicit authorization — recommend it, do not do it unasked.

---

## Phase D — Repository & Front Door

Order matters:

1. `gh_repo.py inspect` — is there already a repo, and what is its visibility?
2. `git_sync.py init` — only when there is no repository. Never re-init.
3. `ignorefix.py` — before the first commit, so junk never enters the index.
4. `gh_repo.py create --visibility X` or `gh_repo.py connect` — one or the other.
5. Apply front-door metadata (description in owner's voice, ≤20 accurate topics, social preview). See [discoverability-and-analytics.md](discoverability-and-analytics.md).
6. `git_sync.py stage`/`commit` — meaningfully, in logical units.
7. `git_sync.py push --expect-visibility X`.

`create` requires an explicit `--visibility`. `push` compares that expectation
against GitHub's actual visibility and refuses on a mismatch. There is no
force-push code path.

Non-fast-forward on push means the remote has commits you do not: pull and
reconcile. Force-pushing over someone's work is not a synchronization strategy.

Commit messages:

```
feat: add CSV export
fix: handle empty input without crashing
docs: rewrite README from measured behaviour
chore: stop tracking Python bytecode
```

Not `update`, not `changes`, not `wip final v2`.

---

## Phase E — Documentation & Community Health

Render templates safely without leftover placeholders:

```bash
python3 scripts/run.py render_template.py --template ./templates/references/README.md --values .gitsy/readme-facts.json --out "$P/README.md" --if-exists skip
python3 scripts/run.py link_check.py --project "$P"
```

Facts you must have before writing:

- the exact install command, run successfully
- the exact usage example, output pasted from a real run
- the runtime requirement (check the actual minimum, don't guess `3.8+`)
- which platforms you actually tested on
- what the project genuinely does not do

Adapt to the project: drop sections that do not apply (`architecture`, `configuration`, `roadmap`, `support`). Add `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, `SUPPORT.md`, `CITATION.cff`, `.env.example`, `.gitattributes`, and `.github/` templates only when warranted by the project's scope, and never invent contact emails or funding links.

Follow [presentation.md](presentation.md) for voice, section ordering, and claims-evidence rules.

---

## Phase F — Presentation

`capture.py --probe` tells you which strategy is possible and why not, when none
is. Strategies in preference order:

1. **web-local** — real running UI via Playwright. Needs `npx playwright install chromium`.
2. **macos-window** — real window via `screencapture -l <id>`. Needs a built `.app`.
3. **cli-output** — real terminal transcript as SVG (`docs/assets/cli-demo.svg`). Always available, always honest.
4. **manual** — a precise shot list for the user.

What is never acceptable as a substitute for a screenshot:

- a stock photo
- a hand-written HTML mockup presented as the app
- an invented dashboard
- a screenshot from a different version dressed up as current

A conceptual diagram (`docs/assets/architecture.svg`) is fine when labeled conceptual, in `alt` text and caption both, and styled for both GitHub light and dark modes.

---

## Phase G — Releases and CI

Version: follow whatever the project already does. No versioning at all → semver,
starting `0.1.0`, and say so in the notes.

Notes: generated from commits since the last tag, grouped. Then **read them
against the diff**. A commit subject that says "fix crash" may be a typo fix.

Artifacts: only formats the project really produces. Verify each exists and has a
plausible size before `gh release create`; give a checksum (`SHA256SUMS.txt`) for anything
downloadable. Distinguish "source archive (generated by GitHub)" from "prebuilt
binary (built here)".

Never overwrite a published release. `release.py publish` refuses when the tag
exists.

CI: propose only workflows whose commands you found in the project (`ci_plan.py`). Mark them
unverified until Actions has run. Do not add a CI badge to the README before the
first green run — a red badge on day one is worse than no badge.

---

## Phase H — Verification & Quality Gates (G1–G20)

```bash
python3 scripts/run.py quality_gate.py --project "$P" --require-license --require-remote
python3 scripts/run.py git_sync.py verify --project "$P"
git clone <url> /tmp/check && cd /tmp/check && python3 -m pytest -q
```

The clone test is the one that matters: it is what a stranger experiences. If the
clone does not run, the repository is not done, regardless of what the gate says.

### The 20 Quality Gates (G1–G20)

| Gate | Name | Pass Criteria |
| :--- | :--- | :--- |
| **G1** | No Secrets | 0 credentials in working tree or git history |
| **G2** | Substantive README | Substantive overview, installation, and usage (not a stub) |
| **G3** | No Placeholders | 0 unrendered `{{...}}` tokens in any published file |
| **G4** | No Broken Links | All local relative links, images, and anchors resolve |
| **G5** | Verified Claims | Every feature, command, and badge verified against real files/runs |
| **G6** | Remote Match | Remote branch and tag refs match local `HEAD` |
| **G7** | License Consistent | `LICENSE` text and package manifests agree |
| **G8** | No Agent Signatures | Zero AI branding or watermark signatures in public docs |
| **G9** | Visual Assets Verified | Real captures or clearly labeled conceptual SVGs; light/dark legible |
| **G10** | Build & Test Truthfulness | Executed commands and pass/fail/skipped status recorded honestly |
| **G11** | `.gitignore` & Hygiene Hardening | Sensitive, OS, and build artifacts excluded without over-broad rules |
| **G12** | CI/CD Workflow Integrity | Workflows only run verified commands with minimal `permissions: contents: read` |
| **G13** | Release & Checksum Verification | Release notes match diff; artifacts exist with verified `SHA256SUMS.txt` |
| **G14** | Community Health Files | Applicable community/security/issue templates present with zero invented contacts |
| **G15** | Repository Front Door & Discoverability | Owner-voice description, ≤20 accurate topics, social preview, default branch |
| **G16** | Accessibility & Alt Text | Descriptive `alt` attributes on all README images/diagrams; no emoji in `alt` text |
| **G17** | Owner Voice & Style Alignment | Matches owner's stated style while keeping facts, commands, and limitations plain |
| **G18** | Level 1 Learning Recorded | Run outcome, gate results, and project profile logged in `.gitsy/learning/` |
| **G19** | Analytics & Confounder Snapshot | Baseline metrics captured with explicit confounder tags; no unverified claims |
| **G20** | Level 2 Privacy & Sanitization | Any promoted global learning stripped of PII, secrets, local paths, and private repo data |

Report every gate in `templates/FINAL_REPORT.template.md`. `FAIL` is a legitimate outcome that still ships value — the user now knows exactly what to fix.

---

## Learning Cycle (Post-Run Closed Loop)

After Phase H completes, close the 8-step learning loop documented in [self-learning.md](self-learning.md):

1. **Observe** → Collect factual signals from discovery, security, CI, and GitHub APIs.
2. **Record (Level 1)** → Write run outcomes, gate results (G1–G20), and metrics snapshots to `<project>/.gitsy/learning/`.
3. **Hypothesize** → Log falsifiable improvement hypotheses in `experiments.json`.
4. **Experiment** → Record baseline metrics and active confounders before applying changes.
5. **Measure** → Re-inspect after an observation window (≥14 days for engagement metrics).
6. **Evaluate Causation** → Apply correlation-vs-causation guards before upgrading any hypothesis.
7. **Sanitize & Promote (Level 2)** → Strip all PII, secrets, paths, and private repo identifiers; validate against `learning/schemas/`.
8. **Enforce & Log** → Update global `learning/` knowledge base, patterns, or gates and append to `learning/improvement-log.md`.
