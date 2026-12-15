# Gitsy Self-Learning Architecture

This directory (`learning/`) stores **Level 2 Global Skill Learning** for Gitsy. It captures reusable, anonymized engineering knowledge across repositories without ever storing project-specific secrets, private URLs, local filesystem paths, or personal identifiers.

---

## 1. Two-Level Self-Learning Architecture

Gitsy separates learning into two strict tiers so project-specific context stays local while generalizable engineering knowledge improves the skill globally.

| Tier | Location | Scope | Allowed Contents |
| :--- | :--- | :--- | :--- |
| **Level 1: Project-Local Learning** | `<project>/.gitsy/learning/` | Single repository | `project-profile.json`, `publishing-history.json`, `metrics-history.json`, local `experiments.json`, project-specific `lessons.json` |
| **Level 2: Global Skill Learning** | `gitsy/learning/` | Cross-project skill knowledge | `knowledge-base.json`, `patterns.json`, `experiments.json`, `tool-discoveries.json`, `improvement-log.md`, `lessons.md`, `schemas/*.schema.json` |

### Promotion Boundary (Level 1 → Level 2)
A finding in Level 1 may only be promoted to Level 2 after:
1. All project identifiers, usernames, emails, local paths, tokens, and proprietary details are stripped.
2. The pattern or lesson is verified against source evidence or observed across independent runs.
3. The resulting entry validates against the corresponding JSON Schema in `learning/schemas/`.

---

## 2. The 8-Step Learning Cycle

Every Gitsy run and post-publish review follows an 8-step closed loop:

1. **Observe** — Collect factual signals during discovery, security scanning, build/test execution, and GitHub inspection (`project_scan.py`, `prepare.py`, `quality_gate.py`).
2. **Record (Level 1)** — Append the run outcome, gate results (G1–G8), and snapshot metrics to `<project>/.gitsy/learning/`.
3. **Hypothesize** — Form a falsifiable hypothesis when a friction point, documentation gap, or discoverability opportunity is observed (for example: *"Adding a verified terminal GIF to a CLI README reduces time-to-first-command"*).
4. **Experiment** — Log the hypothesis and baseline metric in `experiments.json` before applying the change, tagging known confounders.
5. **Measure** — Re-inspect after a meaningful observation window; record both outcome values and any external events (releases, social posts, CI changes).
6. **Evaluate Causation** — Apply correlation-vs-causation guards before upgrading any hypothesis to a pattern or rule.
7. **Sanitize & Promote (Level 2)** — Strip all project-identifying data, validate against `learning/schemas/`, and update `knowledge-base.json`, `patterns.json`, `tool-discoveries.json`, or `lessons.md`.
8. **Enforce & Log** — Incorporate verified rules into Gitsy scripts/references/gates and record the skill evolution in `learning/improvement-log.md`.

---

## 3. Correlation vs. Causation Guards

Repository metrics (stars, clones, views, issue counts) are noisy and heavily influenced by external events. Gitsy enforces the following guards before attributing any metric change to a README, visual, or workflow edit:

- **Single-Change Isolation**: Do not attribute causality if multiple major changes (e.g., new release + README rewrite + social announcement) occurred in the same window.
- **Confounder Tagging**: Every `metrics-history.json` snapshot and `experiments.json` record must list active confounders (`external_blog_post`, `release_announcement`, `hacker_news_or_reddit`, `paid_promotion`, `ci_outage`, `none_observed`).
- **Minimum Sample & Time Window**: Never promote a global pattern from a single repository or a short (<14 day) spike.
- **Explicit Confidence Tiers**:
  - `none` / `low`: Observed correlation only; do not generalize.
  - `medium`: Repeated across >= 2 independent repositories with confounders documented.
  - `high`: Reproducible structural/technical cause (e.g., broken relative image link fixed -> image renders; CI workflow syntax validated -> action runs).
- **Fact-First Override**: Technical correctness (honest limitations, working commands, zero leaked secrets) always outranks engagement metrics. Never adopt a pattern that weakens truthfulness.

---

## 4. Privacy & Sanitization Rules

Level 2 files (`gitsy/learning/**`) are part of the shareable skill repository. They **MUST NOT** contain:

1. **Secrets or Credentials**: API keys, tokens, passwords, private keys, `.env` values, or webhook URLs.
2. **Personal Identifiable Information (PII)**: Real names, email addresses, usernames, or private handles.
3. **Local Filesystem Paths**: Absolute home directories (e.g., `/Users/<name>/...`, `/home/<name>/...`, `C:\Users\...`). Use placeholders like `<project>/` or relative paths.
4. **Private Repository Data**: Private repo names, internal org names, proprietary business logic, or unpublished URLs.
5. **Unverified Claims**: Never record unverified benchmarks, fabricated user metrics, or speculative tool capabilities.

### Verification
- All JSON files under `learning/` must be valid JSON (`python3 -m json.tool`).
- All JSON Schemas under `learning/schemas/` must conform to **JSON Schema Draft-2020-12**.
- Run `secret_scan.py` on `gitsy/` before committing any Level 2 learning updates.
