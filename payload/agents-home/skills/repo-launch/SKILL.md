---
name: repo-launch
description: MUST USE when the user types the trigger word "clone" together with a repository URL (github.com, gitlab.com, codeberg.org, or any git remote) - "clone <link>" means clone it, set it up and launch it. Same for "clone this", "clone it", "set this up", "install this tool", "run this repo", "try this app", "launch this". A bare repo link with no other instruction counts as the same command. Covers stack detection, isolated installs, background launch, port discovery and verified-running reports.
---

# Repo launch

**The trigger word is `clone`.** `clone <repo URL>` — or "clone this", "clone it" — is the whole
instruction: **clone → set up → launch → hand back a URL.** No follow-up questions about which step
they meant or whether to set it up too. Ask only when the repo genuinely forks the work (a monorepo
with five apps and no obvious default; two apps and nothing in the README to choose between them).

A repo link with no other instruction attached is the same command and gets the same result. A link
dropped *inside* another thought ("this does X, like <link>") is not a clone request — that one is
just being discussed.

The deliverable is a process running on this machine the user can open, plus a three-line report.
Never claim it runs without having asked the port and gotten an answer.

## 0. Destination — `~/projects`, always

Everything a repo produces — the clone, the checkout, a tool built from source — lands in
**`~/projects/<repo>`** (`__HOME__/projects`). This is the default: don't ask, don't offer
alternatives. The only thing that overrides it is the user naming a destination themselves.

Never scatter to `~` root, `~/Developer`, `~/Downloads`, `/tmp`, a "beside its siblings" neighbour, or
a subfolder invented for tidiness. One flat root, one directory per repo, name = last path segment
with `.git` stripped. If the user's own projects already sit somewhere else, work where they are and
say so — but never clone a new repo anywhere except `~/projects`.

## 1. Clone

- **Already on disk?** Check `~/projects/<repo>` first — `git -C <path> remote -v` to confirm it's the
  same remote, then reuse it, and `git pull` only when the tree is clean. Never clone over a dirty tree.
- **Otherwise:** `git clone <url> ~/projects/<repo>`.
- Confirm what you got: `git -C ~/projects/<repo> log -1 --format='%h %ad %s' --date=short`.

## 2. Recon — read before running

```sh
cd ~/projects/<repo> && ls && sed -n '1,80p' README.md 2>/dev/null
```

Read these when present — the maintainers' own instructions beat any table:
`AGENTS.md`, `CLAUDE.md`, `CONTRIBUTING.md`, `INSTALL.md`, `docs/`, and anything in `scripts/`.

Then match what you see:

| You see | Stack | Install | Run |
|---|---|---|---|
| `package.json` | Node/JS | the lockfile decides: `pnpm-lock`→`pnpm i`, `bun.lock`→`bun i`, `yarn.lock`→`yarn`, `package-lock`→`npm ci` | `scripts`: `dev` → `start` → `serve`, via the matching runner |
| `pyproject.toml` | Python | `uv sync` if `uv.lock`, else `.venv` + `pip install -e .` | `[project.scripts]` entry, or uvicorn/flask per README |
| `requirements.txt` | Python | `python3 -m venv .venv && .venv/bin/pip install -r requirements.txt` | README |
| `go.mod` | Go | `go build ./...` | `go run ./cmd/...` |
| `Cargo.toml` | Rust | `cargo build` | `cargo run` |
| `docker-compose.yml` | Containers | `docker compose up -d --build` | the published port |
| `Makefile`/`justfile`/`Taskfile` | Task runner | read the targets first — `install`, `dev`, `run` | first target that isn't build/lint/test |
| `flake.nix`, `.devcontainer/`, `.mise.toml` | Pinned env | follow it (`nix develop`, devcontainer, `mise install`) | per file |

**Green flag:** `.env.example` / `.env.sample` / `config.example.*` → copy it to the real name before
launching, filling in only obviously-local values. No real keys invented, ever.

## 3. Runtime versions

Check pins before installing, or you'll debug a phantom error: `.nvmrc`, `.node-version`,
`.python-version`, `.tool-versions`, `rust-toolchain.toml`, `engines` in `package.json`,
`requires-python` in `pyproject.toml`. Use what's already installed (mise/fnm/nvm/pyenv/uv/brew) and
only add a runtime when nothing satisfies the pin. Never `sudo pip install`; never install into the
system Python.

## 4. Install, isolated

- Dependencies live **inside the repo** (`node_modules/`, `.venv/`, `target/`) — never globally.
- A tool built from source lives in `~/projects/<repo>` and runs from there
  (`~/projects/<repo>/target/release/<bin>`, `~/projects/<repo>/bin/...`). Don't copy binaries into
  `~/bin`, `/usr/local/bin` or on `PATH` unless the user asks for that.
- The lockfile picks the package manager. `npm install` into a pnpm repo corrupts the tree.
- Invoke Python by path (`.venv/bin/python`, `.venv/bin/uvicorn`) rather than activating a shell.
- Run the steps you can explain. Skip install hooks that need credentials and say you skipped them.

## 5. Launch — detached, logged, verified

```sh
cd ~/projects/<repo>
( <run command> > /tmp/<repo>.log 2>&1 & echo $! > /tmp/<repo>.pid )
sleep 3 && tail -30 /tmp/<repo>.log
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:<port>/
```

- Long-running server → **background** (`background: true` in the shell tool, or `&` + pidfile).
  Never hold the turn open on a dev server.
- **Port**: prefer the log ("listening on", "Uvicorn running on", "Local:", "Server started") over
  any default. Framework defaults when the log is silent: Next/Nuxt 3000, Vite 5173, Astro 4321,
  Django/FastAPI 8000, Flask 5000, Rails 3000, Jupyter 8888. Compose: the published mapping.
- Port taken → `lsof -nP -iTCP:<port> -sTCP:LISTEN` names the owner; reuse it if it's the same app,
  otherwise move with the app's own `--port` flag.
- Keep the log file — it's the only way a later failure gets diagnosed.
- "Build succeeded" is not "it runs". The `curl` (or a CLI smoke call like `<tool> --help`) is the proof.

## 6. Report — three lines, no essay

- **What** — repo, one clause on what it is.
- **Running** — the URL (or the command and the real reason it isn't up).
- **Again** — `cd <path> && <run command>` · stop with `kill $(cat /tmp/<repo>.pid)`.

Then only the things the user must supply: API keys, a database, a second service.

## When it can't run

Fail visibly, with the fix attached — never report a success you didn't observe.

- **Library, no app** — say so plainly; offer a usage snippet or point at its test suite
  (`pytest`, `npm test`) as the evidence it works.
- **Needs keys / external services / GPU** — list exactly what's missing; launch with placeholders
  only when they're harmless.
- **Build error** — one obvious fix attempt, then paste the actual error line and file.
- **Third-party `postinstall` or `curl | sh` installer** — read the script, tell the user what it
  does, then run it. Never `sudo` for a clone-and-run.
- **Docker required** — check the daemon is up (`docker info`) before blaming the repo.

## Trying without installing

For a CLI the user only wants to poke at, skip the checkout-cheap route: `uvx <pkg>`, `npx <pkg>`,
`go run`, `cargo run`. Reach for these when the ask is "what does this do", not "I want it working".
They cache in the runner's own store, so nothing lands in `~/projects` — the moment the user wants it
kept, clone it and build it under `~/projects/<repo>`.
