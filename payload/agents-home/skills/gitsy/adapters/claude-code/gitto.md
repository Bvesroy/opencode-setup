---
description: Unified Gitto 2.0.0 dispatcher for auditing, optimizing, branding, releasing, and publishing projects.
argument-hint: <command> [project-location]
---

# /gitto — Unified Gitto Command Dispatcher (Claude Code Adapter)

Arguments: `$ARGUMENTS` (usage: `/gitto <command> [project-location]`, where `<command>` is one of `run`, `audit`, `optimize`, `publish`, `release`, `analytics`, `learn`, `improve`, `status`, `verify`).

Default projects root (used automatically when a bare project name is passed): `__HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects`. If no project is specified, default to `.`.

Locate the installed skill directory (`SKILL_ROOT`, typically `~/.claude/skills/gitto`, `~/.claude/skills/gitsy`, `.claude/skills/gitto`, or `~/.agents/skills/gitto`) and read `$SKILL_ROOT/SKILL.md` in full before executing.

Route all commands through `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py`:

- `/gitto status [project]` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py status`
- `/gitto audit <project>` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py audit --project <project>`
- `/gitto optimize <project>` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py optimize --project <project>`
- `/gitto run <project>` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py run --project <project>`
- `/gitto publish <project>` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py publish --project <project>`
- `/gitto release <project>` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py release --project <project>`
- `/gitto verify <project>` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py verify --project <project>`
- `/gitto analytics <project>` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py analytics --project <project>`
- `/gitto learn [project]` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py learn`
- `/gitto improve` -> `python3 -B "$SKILL_ROOT/scripts/run.py" gitto_cli.py improve`
