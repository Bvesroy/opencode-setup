---
description: Unified Gitto 2.0.0 dispatcher for auditing, optimizing, branding, releasing, and publishing projects.
---

# /gitto — OpenCode Command Adapter

Arguments: `$ARGUMENTS` (`<command> [project-location]`, where `<command>` is one of `run`, `audit`, `optimize`, `publish`, `release`, `analytics`, `learn`, `improve`, `status`, `verify`).

Default projects root for bare project names: `__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects` (default to `.` if omitted).

Read the full skill specification from `~/.opencode/skills/gitto/SKILL.md`, `~/.opencode/skills/gitsy/SKILL.md`, or `~/.agents/skills/gitto/SKILL.md`, and execute via:
`python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py <command> [--project <project>]`
