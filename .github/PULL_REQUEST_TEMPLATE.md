## What this changes

<!-- One or two sentences. Link the issue if any. -->

## Checklist

- [ ] `python3 tools/check-payload.py` passes (no literal secrets, no home paths)
- [ ] `node --check bin/opencode-setup.js` and `bash -n install.sh` pass
- [ ] Tested an install into a temp home (`--home /tmp/... --skip-opencode`) or explained why not
- [ ] No filled `.env`, keys, or `*.bak` files included
- [ ] README/docs updated if behavior changed
