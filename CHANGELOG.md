# Changelog

All notable changes to this repository are documented here, grouped by Conventional Commits. Versions follow SemVer; the payload version tracks the setup snapshot date (`1.0.0` = first public snapshot, 2026-12-15).

## 1.0.0 - 2026-12-15

### Features

- Cross-platform installer (`install.sh`, `install.ps1`/`install.cmd`, Node engine via `npx github:Bvesroy/opencode-setup`) for macOS, Linux, Windows and Termux.
- Sanitized payload: OpenCode v2 config (28 providers, MCP servers), 46 agents, commands, plugins, 235-skill library plus config skills, all with `{env:NAME}` credential references instead of literal keys.
- `tools/build-payload.py` regenerates the payload from a live machine setup; `tools/check-payload.py` gates CI on leaked secrets or home paths.

### Notes

- Auth state, sessions, databases and `*.bak` config backups are excluded by design (see `payload/EXCLUDED.md`).
- Machine-only MCP servers (`earshot`, `kimo`, `solidcraft`, `drafting`, `freecad`) ship disabled.
