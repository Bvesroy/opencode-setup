---
description: Prepare, audit, document, brand, and publish a local software project to GitHub with GITSY / Gitto.
---

# /gitsy — OpenCode Command Adapter

Target project location: `$ARGUMENTS` (default to `.` if omitted; bare project names resolve under `__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects`).

Read the full skill specification from `~/.opencode/skills/gitsy/SKILL.md`, `~/.opencode/skills/gitto/SKILL.md`, `.opencode/skills/gitsy/SKILL.md`, or `~/.agents/skills/gitsy/SKILL.md`, and route all commands through `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py`:

1. `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py status --project "${ARGUMENTS:-.}"`
2. `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py audit --project "${ARGUMENTS:-.}"`
3. `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py run --project "${ARGUMENTS:-.}"`
4. `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py verify --project "${ARGUMENTS:-.}"`
