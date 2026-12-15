## What changed in v1.0.0

### Features

- cross-platform OpenCode setup installer with sanitized payload (fd296f8f)

### Documentation

- add Usage section and smoke tests (374f6191)

## Install

macOS / Linux / Termux:

```bash
curl -fsSL https://raw.githubusercontent.com/Bvesroy/opencode-setup/main/install.sh | bash
```

Windows (PowerShell):

```powershell
irm https://raw.githubusercontent.com/Bvesroy/opencode-setup/main/install.ps1 | iex
```

Or with Node from this repo (no npm-registry publish): `npx github:Bvesroy/opencode-setup`

Then fill `~/.config/opencode/.env`, export the values, run `opencode auth login`, and start `opencode`. Full details in the README.

## Notes

Built and packaged from the tagged commit. See `SHA256SUMS.txt` for artifact checksums.
