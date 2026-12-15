---
name: gitto
description: Unified Gitto 2.0.0 dispatcher for auditing, optimizing, branding, releasing, and publishing projects.
---

# /gitto — Qwen Code Command Adapter

Execute `/gitto <command> [project-location]` (`run`, `audit`, `optimize`, `publish`, `release`, `analytics`, `learn`, `improve`, `status`, `verify`). Bare project names resolve under `__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects` (default `.` if omitted).

Load instructions from `~/.qwen/skills/gitto/SKILL.md` or `~/.agents/skills/gitto/SKILL.md`, and route all commands through:
`python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py <command> [--project <project>]`
