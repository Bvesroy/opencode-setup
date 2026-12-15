---
name: gitsy
description: Prepare, audit, document, brand, and publish a local software project to GitHub with GITSY / Gitto.
---

# /gitsy — Qwen Code Command Adapter

Execute the GITSY / Gitto Universal GitHub Publishing workflow on `<project-location>` (or `.` if omitted; bare project names resolve under `__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects`).

Load instructions from `~/.qwen/skills/gitsy/SKILL.md` or `~/.agents/skills/gitsy/SKILL.md`, and route all commands through `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py`:
- `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py status --project "${ARGUMENTS:-.}"`
- `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py audit --project "${ARGUMENTS:-.}"`
- `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py run --project "${ARGUMENTS:-.}"`
- `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py verify --project "${ARGUMENTS:-.}"`
