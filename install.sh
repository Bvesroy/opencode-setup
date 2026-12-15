#!/usr/bin/env bash
# opencode-setup bootstrap for macOS, Linux and Termux.
#
#   curl -fsSL https://raw.githubusercontent.com/Bvesroy/opencode-setup/main/install.sh | bash
#   ./install.sh [--dry-run] [--skip-opencode] [--yes]
#
# If Node.js is available this delegates to bin/opencode-setup.js (the shared
# engine). Otherwise it falls back to a plain copy + token rewrite.
set -euo pipefail

REPO="Bvesroy/opencode-setup"
BRANCH="${OPENCODE_SETUP_BRANCH:-main}"
ARGS=("$@")
DRY=0; SKIP_OC=0
for a in "$@"; do
  case "$a" in
    --dry-run) DRY=1 ;;
    --skip-opencode) SKIP_OC=1 ;;
  esac
done

say() { printf '%s\n' "$*"; }
die() { printf 'error: %s\n' "$*" >&2; exit 1; }

is_termux() { [ -n "${TERMUX_VERSION:-}" ] || case "${PREFIX:-}" in *com.termux*) true;; *) false;; esac; }

# --- locate payload: local checkout next to this script, else download tarball
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]:-/dev/stdin}")" 2>/dev/null && pwd || echo "")"
WORK=""
if [ -n "$SCRIPT_DIR" ] && [ -d "$SCRIPT_DIR/payload/config" ]; then
  ROOT="$SCRIPT_DIR"
else
  WORK="$(mktemp -d)"
  trap 'rm -rf "$WORK"' EXIT
  say "Downloading opencode-setup payload from github.com/$REPO ..."
  if command -v curl >/dev/null 2>&1; then
    curl -fsSL "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" | tar -xz -C "$WORK"
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- "https://codeload.github.com/$REPO/tar.gz/refs/heads/$BRANCH" | tar -xz -C "$WORK"
  else
    die "need curl or wget to download the payload"
  fi
  ROOT="$(find "$WORK" -maxdepth 1 -type d -name 'opencode-setup-*' | head -n1)"
  [ -n "$ROOT" ] && [ -d "$ROOT/payload/config" ] || die "payload download did not contain payload/config"
fi

# --- Termux: make sure node exists so the shared engine can run
if is_termux && ! command -v node >/dev/null 2>&1 && [ "$DRY" -eq 0 ]; then
  if command -v pkg >/dev/null 2>&1; then
    say "Installing Node.js via pkg ..."
    pkg install -y nodejs git >/dev/null 2>&1 || warn="pkg install failed; continuing"
  fi
fi

# --- preferred path: shared Node engine
if command -v node >/dev/null 2>&1 && [ -f "$ROOT/bin/opencode-setup.js" ]; then
  exec node "$ROOT/bin/opencode-setup.js" "${ARGS[@]}"
fi

# --- fallback: plain copy + token rewrite (no Node)
say "Node.js not found - using fallback copy installer."
HOME_DIR="${HOME:?HOME is not set}"
CONFIG_DIR="${XDG_CONFIG_HOME:-$HOME_DIR/.config}/opencode"
AGENTS_DIR="$HOME_DIR/.agents"
OPENCODE_HOME="$HOME_DIR/.opencode"
STAMP="$(date +%Y%m%d-%H%M%S)"

copy_merge() { # src dst label
  local src="$1" dst="$2" label="$3"
  [ -d "$src" ] || return 0
  say "Installing $label -> $dst"
  [ "$DRY" -eq 1 ] && return 0
  mkdir -p "$dst"
  # back up whole target once (cheap, safe) if it already has files
  if [ -n "$(ls -A "$dst" 2>/dev/null)" ]; then
    cp -R "$dst" "$dst.setup-backup-$STAMP"
    say "  previous $label backed up to $dst.setup-backup-$STAMP"
  fi
  cp -R "$src"/. "$dst"/
}
copy_merge "$ROOT/payload/config" "$CONFIG_DIR" "config"
copy_merge "$ROOT/payload/agents-home" "$AGENTS_DIR" "agents home"
copy_merge "$ROOT/payload/opencode-home" "$OPENCODE_HOME" "opencode home"

if [ "$DRY" -eq 0 ]; then
  # token rewrite in text files (portable sed via temp files)
  for root in "$CONFIG_DIR" "$AGENTS_DIR" "$OPENCODE_HOME"; do
    [ -d "$root" ] || continue
    find "$root" -type f \( -name '*.json' -o -name '*.jsonc' -o -name '*.md' -o -name '*.mjs' -o -name '*.js' -o -name '*.ts' -o -name '*.tsx' -o -name '*.py' -o -name '*.sh' -o -name '*.toml' -o -name '*.txt' \) -exec sed -i.bak \
      -e "s#__CONFIG_DIR__#$CONFIG_DIR#g" \
      -e "s#__AGENTS_DIR__#$AGENTS_DIR#g" \
      -e "s#__HOME__#$HOME_DIR#g" {} \;
    find "$root" -name '*.bak' -type f -delete 2>/dev/null || true
  done
  # skill farm symlinks (best effort)
  mkdir -p "$HOME_DIR/skills"
  for d in "$AGENTS_DIR"/skills/* "$CONFIG_DIR"/skills/*; do
    [ -d "$d" ] || continue
    ln -sfn "$d" "$HOME_DIR/skills/$(basename "$d")" 2>/dev/null || true
  done
  # blank env template
  if [ ! -f "$CONFIG_DIR/.env" ] && [ -f "$ROOT/payload/config/.env.example" ]; then
    cp "$ROOT/payload/config/.env.example" "$CONFIG_DIR/.env"
    chmod 600 "$CONFIG_DIR/.env" 2>/dev/null || true
  fi
  say "Wrote env template: $CONFIG_DIR/.env (fill it, then export - see $CONFIG_DIR/ENV-SETUP.txt if present, else docs/ENV-VARS.md)"
fi

if [ "$SKIP_OC" -eq 0 ] && ! command -v opencode >/dev/null 2>&1; then
  say "Installing OpenCode v2 (official install script) ..."
  [ "$DRY" -eq 0 ] && curl -fsSL https://opencode.ai/v2/install | bash || say "  (dry run: skipped)"
fi
say "Done. Next: fill $CONFIG_DIR/.env, export the values, run: opencode auth login, then: opencode"
