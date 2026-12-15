# Contributing

This repo is a personal OpenCode setup packaged for one-command reinstall. The realistic contributions are installer fixes (a platform path that broke, a Termux quirk) and sanitizer hardening.

## Rules that matter

1. **No literal secrets, ever.** Keys are `{env:NAME}` references. `python3 tools/check-payload.py` must pass, and CI runs it.
2. **No absolute home paths in authored payload files.** Use the `__HOME__` / `__CONFIG_DIR__` / `__AGENTS_DIR__` tokens; the installer rewrites them.
3. **Regenerate, don't hand-edit the payload.** Change your live `~/.config/opencode`, then run `python3 tools/build-payload.py` and commit the regenerated `payload/`.
4. Machine-only MCP servers (commands that can't exist on another machine) ship disabled with a note in the README table.

## Test before pushing

```bash
bash tests/smoke.sh   # payload check + syntax + temp-home install test
python3 tools/check-payload.py
node --check bin/opencode-setup.js
bash -n install.sh
# dry-run into a scratch home:
node bin/opencode-setup.js --dry-run --skip-opencode --home /tmp/oc-test
```

CI additionally installs into a temp home on Linux, macOS and Windows runners.
