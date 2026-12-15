---
description: Prepare, audit, document, brand, and publish a local software project to GitHub with GITSY / Gitto.
agent: code
subtask: false
---

# /gitsy — Kilo Code Workflow Adapter

Execute the GITSY / Gitto Universal GitHub Publishing skill on the user-supplied `<project-location>` (or `.` if none was provided; bare project names resolve under `__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects`).

1. Read `~/.kilo/skills/gitsy/SKILL.md` (or `~/.agents/skills/gitsy/SKILL.md`).
2. Route all execution through `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py`:
   - `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py status --project "<project>"`
   - `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py audit --project "<project>"`
   - `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py run --project "<project>"`
   - `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py verify --project "<project>"`
3. Present the structured Final User Report and never bypass G1 security blockers.
