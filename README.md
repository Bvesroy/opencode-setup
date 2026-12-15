# opencode-setup

One command installs my complete OpenCode v2 setup on a fresh machine — config, 28 providers, MCP servers, 46 agents, slash commands, plugins and a 235-skill library — on **macOS, Linux, Windows and Termux**.

No keys are in this repo. Every credential became an `{env:NAME}` reference (OpenCode's official variable substitution), so you fill in your own keys after installing. Nothing about my machine's paths survives either: the installer rewrites placeholders for your home directory.

## Install

**macOS / Linux / Termux**

```bash
curl -fsSL https://raw.githubusercontent.com/Bvesroy/opencode-setup/main/install.sh | bash
```

**Windows (PowerShell)**

```powershell
irm https://raw.githubusercontent.com/Bvesroy/opencode-setup/main/install.ps1 | iex
```

or from `cmd.exe` / an Explorer checkout: `install.cmd`

**Anywhere with Node (also the `npx` path)**

```bash
npx github:Bvesroy/opencode-setup
```

**From a clone** (offline-friendly, same result)

```bash
git clone https://github.com/Bvesroy/opencode-setup.git
cd opencode-setup && ./install.sh        # Windows: .\install.ps1
```

Then finish setup:

```bash
opencode auth login        # for providers that support OAuth/login
# fill your keys (created blank by the installer):
$EDITOR ~/.config/opencode/.env
# export them in your shell — see ~/.config/opencode/ENV-SETUP.txt
opencode
```

Installer flags: `--dry-run` (print, write nothing), `--skip-opencode` (don't install the `opencode` binary), `--yes` (never prompt). PowerShell: `-DryRun -SkipOpencode -Yes`.

## Usage

Day to day nothing changes versus a hand-built setup:

```bash
opencode                  # start the TUI with the installed config
opencode auth login       # add/refresh provider logins (OAuth where supported)
opencode models           # sanity check: your providers/models should list
```

Adding a key later: edit `~/.config/opencode/.env`, re-export it in your shell (see `ENV-SETUP.txt`), restart `opencode`. Updating the whole setup is just re-running the install command from the top of this README — overwritten files are backed up first, and your filled `.env` is preserved.

## What gets installed where

| Payload | Target |
|---|---|
| `payload/config/` | `~/.config/opencode/` — `opencode.json` + `opencode.jsonc` (28 providers + 7 `providers` overrides, 13 MCP servers), `agents/` (44) + `agent/` (2), `commands/`, `plugins/` (sidebar-tps, skills-panel, sse-finish-last), `skills/` (10), `skill-mcp.mjs`, `jev-mcp.mjs`, `cli.json` |
| `payload/opencode-home/commands/` | `~/.opencode/commands/` — `gitto`, `gitsy`, `swarm`, `swarms` |
| `payload/agents-home/` | `~/.agents/` — `skills/` (235 skills), `.skill-lock.json`, `mcp.json` |
| generated | `~/skills/` symlink farm (used by the skills MCP server), `~/.config/opencode/.env` (mode 600, blank template), `ENV-SETUP.txt` |

Re-running the installer is the update path: files merge over the old install and every overwritten file is first backed up to `<target>.setup-backup-<timestamp>/`. Your `.env` keys are preserved across re-runs.

The installer also installs OpenCode v2 itself when missing: Homebrew (`anomalyco/tap/opencode-v2`) or the official install script on macOS, the official script / npm `@opencode/cli` on Linux, npm or the official Windows zip on Windows, and `pkg install nodejs` + npm on Termux.

## Keys (38 environment variables)

The configs reference 38 variables — one `*_API_KEY` per provider (plus `TREG_API_KEY`, `JEV_API_KEY`, `NUN_BASE_PATH`). The installer writes them blank into `~/.config/opencode/.env`. The full list with what each one unlocks: [docs/ENV-VARS.md](docs/ENV-VARS.md) · template: [.env.example](.env.example).

OpenCode substitutes `{env:NAME}` from the process environment (unset = empty string), so export them in your shell profile, or `source` the `.env` file — `ENV-SETUP.txt` in your config dir has copy-paste lines for bash/zsh, fish and PowerShell.

## Deliberately not included

`payload/EXCLUDED.md` is the exact list. Short version: auth state (`auth.json`, `mcp-auth.json`), session history and the SQLite database, logs/snapshots, the local service password (`service.json`), all the `*.bak` config backups (they contain old literal keys — that is why this repo exists with env refs), OpenCode platform binaries in `~/.opencode/bin`, and regenerable junk (`.git` dirs inside skills, `__pycache__`).

Five MCP servers are installed **disabled** because they point at projects/binaries that only exist on my machine: `earshot`, `kimo`, `solidcraft`, `drafting`, `freecad`. Re-enable them in `opencode.jsonc`/`opencode.json` once the local tool exists at the configured command.

## Uninstall

Delete the installed trees (your shell/keys are untouched):

```bash
rm -rf ~/.config/opencode ~/.agents/skills ~/.opencode/commands ~/skills
# optional: opencode uninstall   (removes the binary, keeps config directories)
```

## Rebuilding the payload from a machine

```bash
python3 tools/build-payload.py   # re-sanitizes ~/.config/opencode + ~/.agents into payload/
python3 tools/check-payload.py   # fails on literal keys, live home paths, undocumented env refs
npm test                          # node --check + payload check
```

`build-payload.py` is how this payload was made: literal keys become `{env:…}`, `{file:…}` key refs become env refs, absolute home paths become `__HOME__`/`__CONFIG_DIR__`/`__AGENTS_DIR__` tokens the installer rewrites, and machine-only MCP commands get disabled.

## Verification status (honest list)

- macOS (Apple Silicon, OpenCode v2.5.1): full install into an isolated home verified — Node engine and the no-Node `install.sh` fallback both run clean, re-runs back up overwritten files, and `opencode models` / `opencode debug agents` load the installed payload (custom providers and agents appear).
- Linux + Windows: CI installs into a temp home on `ubuntu-latest` / `windows-latest` / `macos-latest` and runs the payload checks on every push (see the CI badge). The PowerShell installer additionally has a native fallback when Node is absent.
- Termux: covered by the same installer (`pkg install nodejs` path) but **not yet run on a real device** — if `opencode` itself won't run under Termux's libc on your device, the config install still completes and tells you.

## Security

Found a leaked key or a bug in the sanitizer? See [SECURITY.md](SECURITY.md). Rule of this repo: **if a value unlocks an account, it becomes an env var name, never a literal.** `tools/check-payload.py` enforces it in CI.

## License

MIT for the installer, tooling and authored configuration (see [LICENSE](LICENSE)). Vendored skills keep their own authors' licenses — sources in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
