# Gitto 2.0 Self-Learning Architecture

Gitto improves across runs through a two-level, privacy-preserving self-learning system. Project-specific history stays inside the target repository's local `.gitsy/learning/` directory, while anonymized, verified engineering knowledge is promoted to the skill's global `learning/` directory.

> See [../learning/README.md](../learning/README.md) and `learning/schemas/*.schema.json` for the canonical JSON schemas and global store.

---

## 1. Two-Level Learning Architecture

| Tier | Location | Scope | Contents |
| :--- | :--- | :--- | :--- |
| **Level 1: Project-Local Learning** | `<project>/.gitsy/learning/` | Single repository | `project-profile.json`, `publishing-history.json`, `metrics-history.json`, local `experiments.json`, project-specific `lessons.json` |
| **Level 2: Global Skill Learning** | `learning/` (inside skill repo) | Cross-project skill knowledge | `knowledge-base.json`, `patterns.json`, `experiments.json`, `tool-discoveries.json`, `improvement-log.md`, `lessons.md`, `schemas/*.schema.json` |

### Gate Alignment
- **G18 (Level 1 Learning Recorded)**: Run outcome, gate results (G1–G20), and project profile are logged in `<project>/.gitsy/learning/`.
- **G19 (Analytics & Confounder Snapshot)**: Baseline or follow-up metrics are recorded with mandatory confounder tags.
- **G20 (Level 2 Privacy & Sanitization)**: Any entry promoted to `learning/` is stripped of secrets, PII, local paths, and private repo identifiers, and validated against `learning/schemas/`.

---

## 2. The 8-Step Learning Cycle

Every Gitto run and post-publish review executes this closed loop:

1. **Observe** — Collect factual signals during discovery, security scanning, build/test execution, and GitHub inspection (`project_scan.py`, `prepare.py`, `quality_gate.py`).
2. **Record (Level 1)** — Append the run outcome, gate statuses (G1–G20), and snapshot metrics to `<project>/.gitsy/learning/publishing-history.json` and `metrics-history.json`.
3. **Hypothesize** — Form a falsifiable hypothesis when a friction point, documentation gap, or discoverability opportunity is observed (e.g., *"Adding a verified terminal SVG to a CLI README improves first-command clarity"*).
4. **Experiment** — Log the hypothesis, target metric, and baseline value in `experiments.json` before applying the change, with active confounders tagged.
5. **Measure** — Re-inspect after a meaningful observation window (minimum 14 days for engagement/traffic metrics); record outcome values and any external events.
6. **Evaluate Causation** — Apply correlation-vs-causation guards before upgrading any hypothesis to a reusable pattern.
7. **Sanitize & Promote (Level 2)** — Strip all project-identifying data, validate against `learning/schemas/*.schema.json`, and update `knowledge-base.json`, `patterns.json`, `tool-discoveries.json`, or `lessons.md`.
8. **Enforce & Log** — Incorporate verified rules into Gitto scripts, references, or quality gates and record the skill evolution in `learning/improvement-log.md`.

---

## 3. Correlation vs. Causation Guards

Repository metrics (stars, clones, views, open issues) are noisy and heavily influenced by external events. Never upgrade a hypothesis to a global pattern unless it passes all five guards:

1. **Single-Change Isolation**: Do not attribute causality if multiple major changes (e.g., release + README rewrite + social post) occurred in the same window.
2. **Confounder Tagging**: Every `metrics-history.json` snapshot and `experiments.json` record must list active confounders (`external_blog_post`, `release_announcement`, `hacker_news_or_reddit`, `paid_promotion`, `ci_outage`, `none_observed`).
3. **Minimum Sample & Window**: Never promote a global engagement pattern from a single repository or a short (<14 day) spike.
4. **Explicit Confidence Tiers**:
   - `none` / `low`: Observed correlation only — do not generalize.
   - `medium`: Repeated across ≥ 2 independent repositories with confounders documented.
   - `high`: Reproducible structural/technical cause (e.g., fixing a broken relative image path makes the image render; fixing invalid YAML makes CI run).
5. **Fact-First Override**: Technical correctness (honest limitations, working commands, zero leaked secrets) always outranks engagement metrics. Never adopt a pattern that weakens truthfulness.

---

## 4. Privacy & Sanitization Rules (Gate G20)

Level 2 files (`learning/**`) are part of the shareable skill repository and **MUST NOT** contain:

- **Secrets or Credentials**: API keys, tokens, passwords, private keys, `.env` values, or webhook URLs.
- **Personal Identifiable Information (PII)**: Real names, email addresses, usernames, or private handles.
- **Local Filesystem Paths**: Absolute home directories (`/Users/<name>/...`, `/home/<name>/...`, `C:\Users\...`). Use `<project>/` or relative paths.
- **Private Repository Data**: Private repo names, internal org names, proprietary business logic, or unpublished URLs.
- **Unverified Claims**: Unverified benchmarks, fabricated user metrics, or speculative tool capabilities.

### Verification Before Committing Level 2 Updates
```bash
python3 -m json.tool learning/knowledge-base.json > /dev/null
python3 -m json.tool learning/patterns.json > /dev/null
python3 -m json.tool learning/experiments.json > /dev/null
python3 -m json.tool learning/tool-discoveries.json > /dev/null
python3 scripts/run.py secret_scan.py --project . --history
```
