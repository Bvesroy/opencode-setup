# GitHub Discoverability & Analytics Guide

Gitto 2.0 treats repository discoverability and post-publish analytics as engineering disciplines governed by the same honesty rule as code and documentation: **never invent metrics, never pad topics, and never mistake correlation for causation.**

---

## 1. Repository Front Door (Gate G15)

A visitor evaluates a repository in roughly eight seconds. Optimize the front door with accurate metadata:

| Element | Rule | Source of Truth |
| :--- | :--- | :--- |
| **Description** | One sentence explaining what the software does and for whom, written in the owner's stated voice (or plain developer prose by default). Emoji never replace a fact. | `README.md` opening + owner style |
| **Topics** | Up to 20 lowercase, hyphenated GitHub topics (`cli`, `python`, `security`, etc.) that match actual languages, frameworks, and problem domains. Never add aspirational or unrelated trending tags. | `project_scan.py` languages, dependencies, `app_type` |
| **Homepage URL** | Only set if a live, verified documentation site or project page exists and returned HTTP 200. | Verified URL check |
| **Social Preview** | 1280×640 image (`docs/assets/social-preview.svg` or PNG export) reflecting real product identity, legible in light and dark contexts. | `capture_and_brand.py` |
| **Default Branch** | `main` unless the repository already has an established default branch. | `gh_repo.py inspect` |
| **Pinned Release** | Current tagged release with verified assets and `SHA256SUMS.txt` when releases are used. | `release.py` |

### Applying Topics & Description via `gh`
```bash
gh repo edit --description "<one-sentence description>"
gh repo edit --add-topic "<topic-1>,<topic-2>"
```

---

## 2. README & Search Discoverability

- **Title + First Paragraph**: GitHub search indexes the repository name, description, topics, and README text. Place concrete nouns (what the tool accepts, outputs, and runs on) in the first two sentences.
- **Descriptive Alt Text (Gate G16)**: Screen readers and search indexers read `alt` attributes on images and SVGs. Write concise, factual descriptions (e.g., `alt="Terminal output of gitto quality_gate.py passing 8 gates"`); never put emoji inside `alt` text.
- **Section Headings**: Use standard, scannable headings (`Overview`, `Installation`, `Quick Start`, `Configuration`, `Limitations`, `License`) so both humans and search crawlers locate key details immediately.
- **No Badge Walls**: Only include badges backed by an existing file, real release tag, or a CI workflow that has actually run green.

---

## 3. Analytics Snapshot & Confounder Tracking (Gate G19)

When capturing repository health and engagement metrics (via `gh api` or GitHub Insights), record a structured snapshot in `<project>/.gitsy/learning/metrics-history.json` conforming to `learning/schemas/metrics-history.schema.json`.

### Tracked Fields
- `captured_at`: ISO-8601 UTC timestamp
- `stars`, `forks`, `watchers`, `open_issues`: integer counts directly observed from GitHub API
- `clones_14d`, `views_14d`, `unique_visitors_14d`: 14-day traffic counts when push-access insights are available (otherwise `null`, never estimated)
- `ci_pass_rate`: `0.0`–`1.0` ratio from observed workflow runs (otherwise `null`)
- `readme_word_count`, `broken_links_count`: local measurements from `link_check.py` / `quality_gate.py`
- `confounders`: mandatory array of active external factors

### Mandatory Confounder Tags
Every snapshot **must** explicitly tag any active confounders so later analysis does not falsely credit documentation edits for external spikes:

- `external_blog_post`
- `release_announcement`
- `hacker_news_or_reddit`
- `paid_promotion`
- `ci_outage`
- `none_observed`

---

## 4. Reporting Rules

In `templates/FINAL_REPORT.template.md`:
1. Report exact observed counts or `N/A (not available)` when offline or lacking admin/push traffic scope.
2. Never extrapolate partial 14-day traffic into monthly or yearly estimates.
3. Keep technical truthfulness (working commands, honest limitations, zero leaked secrets) above engagement optimization at all times.
