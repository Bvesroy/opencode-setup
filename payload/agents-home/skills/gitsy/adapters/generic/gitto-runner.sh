#!/usr/bin/env bash
# Gitto Standalone CLI Runner (Generic Adapter for any terminal or agent)
# Usage: ./gitto-runner.sh <command> [options...]
#        ./gitto-runner.sh --help

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_DIR="$(cd "$SCRIPT_DIR/../.." && pwd)"

usage() {
  cat <<'EOF'
Gitto Standalone CLI Runner
Usage:
  gitto-runner.sh <command> [options...]
  gitto-runner.sh --help

Default projects root (for bare project names):
  __HOME__/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My Drive/Projects

Commands:
  run, audit, optimize, publish, release, analytics, learn, improve, status, verify
EOF
}

if [ $# -eq 0 ]; then
  usage >&2
  exit 2
fi

if [ "$1" = "-h" ] || [ "$1" = "--help" ]; then
  usage
  echo ""
  exec python3 -B "$SKILL_DIR/scripts/run.py" gitto_cli.py --help
fi

exec python3 -B "$SKILL_DIR/scripts/run.py" gitto_cli.py "$@"
