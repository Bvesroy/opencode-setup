# Gitsy Skill Improvement Log

Tracks versioned architectural, workflow, and quality-gate improvements to the Gitsy skill.

---

## v1.0.0 → v2.0.0 (Baseline)

- **Date**: 2026-12-14
- **Milestone**: Establish two-level self-learning infrastructure (`learning/`)
- **Changes**:
  - Defined the separation between **Level 1 (Project-Local Learning)** under `<project>/.gitsy/learning/` and **Level 2 (Global Skill Learning)** under `gitsy/learning/`.
  - Added 8 JSON Schema Draft-2020-12 contracts in `learning/schemas/` covering project profiles, publishing history, metrics history, experiments, lessons, improvement backlog, tool discoveries, and knowledge base.
  - Seeded `learning/knowledge-base.json` with verified README and verification strategies for 11 project types (`cli`, `web-app`, `desktop-app`, `ai-agent`, `ml`, `robotics`, `api-sdk`, `library`, `infra`, `research`, `dev-tool`).
  - Seeded `learning/patterns.json` with core presentation, discoverability, and security hygiene patterns.
  - Seeded `learning/tool-discoveries.json` with a curated 10-tool OSS ecosystem catalogue (`gitleaks`, `trufflehog`, `osv-scanner`, `ruff`, `actionlint`, `lychee`, `vhs`, `playwright`, `syft`, `markdownlint-cli2`).
  - Documented the 8-step learning cycle, correlation-vs-causation guards, and strict Level 2 privacy sanitization rules in `learning/README.md`.
- **Verification**:
  - All JSON files validated with `python3 -m json.tool`.
  - No project-specific secrets, PII, or local paths stored in `learning/`.
