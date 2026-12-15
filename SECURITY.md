# Security

## Reporting a leak or vulnerability

Open a private security advisory on GitHub (Security → Advisories → New draft), or open an issue with **no secret values in it** if the finding is not exploitable by itself. Never paste a live API key into an issue, PR, or commit — describe the variable name and file location instead.

Highest-value reports for this repo:

- a literal credential, token, password or private key anywhere in `payload/`
- an absolute home path or personal identifier in authored payload files
- the sanitizer (`tools/build-payload.py`) missing a secret-shaped field
- an installer path that writes secrets with loose permissions (`.env` must be mode 600 on POSIX)

## How secrets are kept out

- Every `apiKey` / `Authorization` / `*_API_KEY` value in the source configs was replaced with `{env:NAME}` before publishing; `{file:…}` references became env refs too.
- Auth state (`~/.local/share/opencode/auth.json`, `mcp-auth.json`, databases, sessions) is excluded from the payload entirely — see `payload/EXCLUDED.md`.
- `tools/check-payload.py` fails CI on literal `apiKey` values, undocumented `{env:…}` references, or source-machine home paths in authored files.

## If you fork this for your own setup

Your old config backups (`opencode.jsonc.bak*`) may still contain literal keys on your machine. They never enter this repo, but treat any key that ever sat in plaintext on a synced/shared disk as exposed and rotate it.
