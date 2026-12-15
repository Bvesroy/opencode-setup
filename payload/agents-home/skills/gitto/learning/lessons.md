# Gitsy Global Lessons Learned

Sanitized, cross-project engineering lessons promoted from v1.0.0 audits and skill reviews. All entries obey Level 2 privacy rules (no project names, PII, credentials, or local filesystem paths).

---

## L-001: Verify Every Claim Against Executed Output or Inspected Source
- **Date**: 2026-12-14
- **Category**: `documentation`
- **Severity**: `critical`
- **Summary**: READMEs drafted from directory names or package metadata alone frequently overclaim unimplemented features or broken commands.
- **Root Cause**: Treating inferred intent as verified software behavior.
- **Actionable Rule**: Only document commands, flags, platforms, and features directly observed in inspected source files or executed tool output; state unverified areas explicitly in a Limitations section.

## L-002: Run Read-Only Audit Before Modifying Repository State
- **Date**: 2026-12-14
- **Category**: `workflow`
- **Severity**: `high`
- **Summary**: Writing `.gitignore` rules, docs, or assets before a full baseline scan risks masking tracked secrets or overwriting user-authored files.
- **Root Cause**: Mutating the working tree before establishing a complete inventory of tracked files, git history, and existing documentation.
- **Actionable Rule**: Always run read-only discovery and secret/history scanning (`prepare.py`, `secret_scan.py --history`) before staging or writing any repository changes.

## L-003: Keep Core Automation Zero-Dependency (Python Stdlib)
- **Date**: 2026-12-14
- **Category**: `workflow`
- **Severity**: `medium`
- **Summary**: External CLI tools (`gitleaks`, `vhs`, `playwright`, `actionlint`) improve depth when present, but hard dependencies cause skill failures in constrained sandboxes.
- **Root Cause**: Assuming optional ecosystem binaries are pre-installed in every host environment.
- **Actionable Rule**: Keep all core Gitsy scripts in Python 3 stdlib and treat external OSS tools as optional enhancements recorded in `tool-discoveries.json`.

## L-004: Guard Against Broad `.gitignore` Wildcards
- **Date**: 2026-12-14
- **Category**: `security`
- **Severity**: `high`
- **Summary**: Overly broad ignore patterns (e.g., `*.json`, `build/`, `config*`) silently hide legitimate source or configuration files while failing to block nested `.env.*` or key files.
- **Root Cause**: Applying generic boilerplate ignore templates instead of surgical path-specific rules.
- **Actionable Rule**: Use surgical `.gitignore` additions scoped to detected secret/artifact paths and verify tracked files with `git status` after updating.

## L-005: Separate Correlation from Causation in Repository Metrics
- **Date**: 2026-12-14
- **Category**: `discoverability`
- **Severity**: `medium`
- **Summary**: Star or clone spikes following a README update are often caused by concurrent releases or external social posts rather than the README edit itself.
- **Root Cause**: Evaluating metric deltas without logging external confounders or waiting for a sufficient observation window.
- **Actionable Rule**: Record active confounders in every `metrics-history.json` snapshot and `experiments.json` entry, and require multi-repo evidence before promoting a pattern to Level 2.
