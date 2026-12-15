#!/usr/bin/env bash
# Smoke tests: payload safety + installer dry/real run into a temp home.
# CI (.github/workflows/ci.yml) runs the same checks per-OS.
set -euo pipefail
cd "$(dirname "$0")/.."

python3 tools/check-payload.py
node --check bin/opencode-setup.js
bash -n install.sh
python3 -c "import json; json.load(open('payload/config/opencode.jsonc')); json.load(open('payload/config/opencode.json')); print('configs parse OK')"

TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
node bin/opencode-setup.js --dry-run --skip-opencode --yes \
  --home "$TMP" --config-dir "$TMP/.config/opencode" \
  --agents-dir "$TMP/.agents" --opencode-home "$TMP/.opencode" >/dev/null
test -z "$(find "$TMP" -type f | head -1)" || { echo "FAIL: dry run wrote files"; exit 1; }

node bin/opencode-setup.js --skip-opencode --yes \
  --home "$TMP" --config-dir "$TMP/.config/opencode" \
  --agents-dir "$TMP/.agents" --opencode-home "$TMP/.opencode" >/dev/null
test -f "$TMP/.config/opencode/opencode.jsonc"
test -f "$TMP/.config/opencode/.env"
test -f "$TMP/.agents/skills/gitto/SKILL.md"
test -f "$TMP/.opencode/commands/gitto.md"
if grep -q '__CONFIG_DIR__' "$TMP/.config/opencode/opencode.jsonc"; then
  echo "FAIL: unreplaced token after install"; exit 1
fi
echo "smoke OK"
