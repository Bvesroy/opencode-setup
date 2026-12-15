---
description: Prepare, audit, document, brand, and publish a local software project to GitHub with GITSY / Gitto.
argument-hint: <project-location>
---

# /gitsy — Universal GitHub Publishing Workflow (Claude Code Adapter)

Target project location: `$ARGUMENTS` (if empty, use the current working directory `.`; if a bare project name is given, `gitto_cli.py` resolves it under the default projects root `__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects`).

Locate the installed skill directory (`SKILL_ROOT`, typically `~/.claude/skills/gitsy`, `~/.claude/skills/gitto`, `.claude/skills/gitsy`, or `~/.agents/skills/gitsy`) and read `$SKILL_ROOT/SKILL.md` in full before executing any step.

All script invocations MUST route through `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py ...`:

1. Check environment and tool status:
   `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py status --project "${ARGUMENTS:-.}"`
2. Run read-only project discovery, security scan, and G1–G20 quality gate audit:
   `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py audit --project "${ARGUMENTS:-.}" --out /tmp/gitsy_audit.json`
3. Run the end-to-end orchestration pipeline (or `optimize` -> `publish` -> `release` -> `verify`):
   `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py run --project "${ARGUMENTS:-.}" --out /tmp/gitsy_run.json`
4. Verify final publication readiness:
   `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py verify --project "${ARGUMENTS:-.}"`
