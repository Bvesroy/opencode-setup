#!/usr/bin/env bash
# Universal Installer for the GITSY / Gitto Agent Skill
# Supports: --target all|opencode|claude-code|gemini-cli|qwen-code|kilo-code|generic
#           --scope global|project (default: global)
#           --dest-root <path> (optional custom root directory for testing/sandboxes)

set -euo pipefail

INSTALL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_SRC="$(cd "$INSTALL_DIR/.." && pwd)"

TARGET="all"
SCOPE="global"
DEST_ROOT="$HOME"

while [ $# -gt 0 ]; do
  case "$1" in
    --target)
      if [ $# -lt 2 ]; then
        echo "Error: --target requires a value" >&2
        exit 2
      fi
      TARGET="$2"; shift 2 ;;
    --scope)
      if [ $# -lt 2 ]; then
        echo "Error: --scope requires a value" >&2
        exit 2
      fi
      SCOPE="$2"; shift 2 ;;
    --dest-root)
      if [ $# -lt 2 ]; then
        echo "Error: --dest-root requires a value" >&2
        exit 2
      fi
      DEST_ROOT="$2"; shift 2 ;;
    -h|--help)
      echo "Usage: $0 [--target all|opencode|claude-code|gemini-cli|qwen-code|kilo-code|generic] [--scope global|project] [--dest-root <path>]"
      exit 0 ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
done

copy_skill_tree() {
  local dest="$1"
  mkdir -p "$dest"
  local abs_dest
  abs_dest="$(cd "$dest" 2>/dev/null && pwd || true)"
  local abs_src
  abs_src="$(cd "$SKILL_SRC" && pwd)"
  if [ "$abs_dest" != "$abs_src" ]; then
    local items=()
    for item in SKILL.md README.md LICENSE scripts templates references adapters docs learning; do
      if [ -e "$SKILL_SRC/$item" ]; then
        items+=("$item")
      fi
    done
    (
      cd "$SKILL_SRC" && tar -cf - \
        --exclude='__pycache__' \
        --exclude='*.pyc' \
        --exclude='.DS_Store' \
        --exclude='.git' \
        "${items[@]}"
    ) | (cd "$dest" && tar -xf -)
  fi
  echo "  [+] Installed skill bundle -> $dest"
}

install_skill_pair() {
  local skills_dir="$1"
  copy_skill_tree "$skills_dir/gitsy"
  copy_skill_tree "$skills_dir/gitto"
}

install_universal_standard() {
  local base="$1"
  install_skill_pair "$base/.agents/skills"
}

install_claude_code() {
  local base="$1"
  install_skill_pair "$base/.claude/skills"
  mkdir -p "$base/.claude/commands"
  cp "$SKILL_SRC/adapters/claude-code/gitsy.md" "$base/.claude/commands/gitsy.md"
  cp "$SKILL_SRC/adapters/claude-code/gitto.md" "$base/.claude/commands/gitto.md"
  echo "  [+] Installed Claude Code slash commands -> $base/.claude/commands/{gitsy.md,gitto.md}"
}

install_gemini_cli() {
  local base="$1"
  install_skill_pair "$base/.gemini/skills"
  mkdir -p "$base/.gemini/commands"
  cp "$SKILL_SRC/adapters/gemini-cli/gitsy.toml" "$base/.gemini/commands/gitsy.toml"
  cp "$SKILL_SRC/adapters/gemini-cli/gitto.toml" "$base/.gemini/commands/gitto.toml"
  echo "  [+] Installed Gemini CLI custom commands -> $base/.gemini/commands/{gitsy.toml,gitto.toml}"
}

install_opencode() {
  local base="$1"
  install_skill_pair "$base/.opencode/skills"
  mkdir -p "$base/.opencode/commands"
  cp "$SKILL_SRC/adapters/opencode/gitsy.md" "$base/.opencode/commands/gitsy.md"
  cp "$SKILL_SRC/adapters/opencode/gitto.md" "$base/.opencode/commands/gitto.md"
  echo "  [+] Installed OpenCode slash commands -> $base/.opencode/commands/{gitsy.md,gitto.md}"
}

install_qwen_code() {
  local base="$1"
  install_skill_pair "$base/.qwen/skills"
  mkdir -p "$base/.qwen/commands"
  cp "$SKILL_SRC/adapters/qwen-code/gitsy.md" "$base/.qwen/commands/gitsy.md"
  cp "$SKILL_SRC/adapters/qwen-code/gitto.md" "$base/.qwen/commands/gitto.md"
  echo "  [+] Installed Qwen Code slash commands -> $base/.qwen/commands/{gitsy.md,gitto.md}"
}

install_kilo_code() {
  local base="$1"
  install_skill_pair "$base/.kilo/skills"
  mkdir -p "$base/.kilo/commands"
  cp "$SKILL_SRC/adapters/kilo-code/gitsy.md" "$base/.kilo/commands/gitsy.md"
  cp "$SKILL_SRC/adapters/kilo-code/gitto.md" "$base/.kilo/commands/gitto.md"
  if [ "$SCOPE" = "global" ]; then
    mkdir -p "$base/.config/kilo/commands"
    cp "$SKILL_SRC/adapters/kilo-code/gitsy.md" "$base/.config/kilo/commands/gitsy.md"
    cp "$SKILL_SRC/adapters/kilo-code/gitto.md" "$base/.config/kilo/commands/gitto.md"
  fi
  echo "  [+] Installed Kilo Code skill & workflows -> $base/.kilo/commands/{gitsy.md,gitto.md}"
}

if [ "$SCOPE" = "project" ] && [ "$DEST_ROOT" = "$HOME" ]; then
  DEST_ROOT="$(pwd)"
fi

echo "Installing GITSY & Gitto (target=$TARGET, scope=$SCOPE, root=$DEST_ROOT)..."
install_universal_standard "$DEST_ROOT"

case "$TARGET" in
  all)
    install_claude_code "$DEST_ROOT"
    install_gemini_cli "$DEST_ROOT"
    install_opencode "$DEST_ROOT"
    install_qwen_code "$DEST_ROOT"
    install_kilo_code "$DEST_ROOT"
    ;;
  claude-code) install_claude_code "$DEST_ROOT" ;;
  gemini-cli)  install_gemini_cli "$DEST_ROOT" ;;
  opencode)    install_opencode "$DEST_ROOT" ;;
  qwen-code)   install_qwen_code "$DEST_ROOT" ;;
  kilo-code)   install_kilo_code "$DEST_ROOT" ;;
  generic)     echo "  [+] Generic standard installed under $DEST_ROOT/.agents/skills/{gitsy,gitto}" ;;
  *) echo "Unsupported target: $TARGET" >&2; exit 1 ;;
esac

echo "GITSY & Gitto installation complete. Invoke with: /gitsy <project-location> or /gitto <command> <project-location>"
