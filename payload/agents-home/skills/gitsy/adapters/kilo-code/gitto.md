---
description: Unified Gitto 2.0.0 dispatcher for auditing, optimizing, branding, releasing, and publishing projects.
agent: code
subtask: false
---

# /gitto — Kilo Code Workflow Adapter

Execute `/gitto <command> [project-location]` where `<command>` is one of `run`, `audit`, `optimize`, `publish`, `release`, `analytics`, `learn`, `improve`, `status`, `verify`. Bare project names resolve under `__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects` (default `.` if omitted).

1. Read `~/.kilo/skills/gitto/SKILL.md` (or `~/.agents/skills/gitto/SKILL.md`).
2. Route the requested subcommand through:
   `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py <command> [--project "<project>"]`
3. Present the structured output and respect G1 security blockers and user authorization rules.
