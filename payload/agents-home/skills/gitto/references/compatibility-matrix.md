# Cross-Agent Compatibility Matrix

Gitto (`gitto`, invoked via `/gitto` with backward-compatible `/gitsy` support) distinguishes between **Tested** compatibility (actually executed and recorded on this environment) and **Expected** / **Theoretical** compatibility (conforms to the open `.agents/skills` specification, not yet executed end-to-end in that host on this machine).

> See [compatibility.md](compatibility.md) for the exact list of tested scripts, environment details, and known limits.

| Agent / Platform | Skill Discovery Path | Slash Command / Invocation | Subagent Support | Compatibility Status |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity / Gemini Workspace** | `~/.agents/skills/gitsy/SKILL.md` | `/gitto` (backward-compatible `/gitsy`) | Yes (`invoke_subagent`) | **Tested** — skill registered and scripts/selftests executed |
| **OpenCode** ([Docs](https://skills-hub.ai/opencode-skills)) | `~/.agents/skills/`, `~/.config/opencode/skills/`, `~/.claude/skills/` | `/gitto` / `/gitsy` or native `skill` tool | Yes (OpenCode Agents) | **Tested** — skill discovered at `~/.agents/skills/gitsy/` |
| **Claude Code** ([Docs](https://code.claude.com/docs/en/skills)) | `~/.claude/skills/gitsy/SKILL.md` & `.claude/skills/gitsy/SKILL.md` | `/gitto` / `/gitsy` via `adapters/claude-code/gitsy.md` | Yes (`.claude/agents/`) | **Expected** — spec-compliant; `install/claude-code/` symlinks it |
| **Gemini CLI** ([Docs](https://geminicli.com/docs/cli/custom-commands/)) | `~/.gemini/skills/gitsy/SKILL.md` & `.agents/skills/gitsy/SKILL.md` | `/gitto` / `/gitsy` via `adapters/gemini-cli/gitsy.toml` | Yes (Subagents) | **Expected** — spec-compliant; `install/gemini-cli/` configures it |
| **Qwen Code** ([Docs](https://qwenlm.github.io/qwen-code-docs/en/users/features/skills/)) | `~/.qwen/skills/gitsy/SKILL.md` & `.agents/skills/gitsy/SKILL.md` | `/gitto` / `/gitsy` via `adapters/qwen-code/gitsy.md` | Yes (SubAgents) | **Expected** — spec-compliant; `install/qwen-code/` configures it |
| **Kilo Code** ([Docs](https://kilo.ai/docs/customize/skills)) | `~/.kilo/skills/gitsy/SKILL.md` & `~/.agents/skills/gitsy/SKILL.md` | `/gitto` / `/gitsy` via `adapters/kilo-code/gitsy.md` | Yes (`subtask: true`) | **Expected** — spec-compliant; `install/kilo-code/` configures it |
| **OpenAI Codex CLI / Cursor / GitHub Copilot** | `~/.agents/skills/`, `.agents/skills/`, `~/.cursor/skills/`, `~/.copilot/skills/` | Model-loaded from `SKILL.md` description | Varies by host | **Expected** — spec-compliant via `.agents/skills` standard |
| **Generic / Other Agents** | `.agents/skills/gitsy/SKILL.md` | `adapters/generic/gitsy-runner.sh` | Varies by host | **Unknown** — runner wrapper provided, not tested per host |
