#!/usr/bin/env bash
# GITSY Standalone CLI Runner (Generic Adapter for any terminal or agent)
# Usage: ./gitsy-runner.sh <project-location> [--apply-watermarks] [--version v0.1.0]

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SKILL_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

usage() {
  cat <<'EOF'
GITSY Standalone CLI Runner
Usage:
  gitsy-runner.sh <project-location> [--apply-watermarks] [--version v0.1.0]
  gitsy-runner.sh --help

Options:
  --apply-watermarks   Apply AI watermark metadata during Phase C audit
  --version <ver>      Release version tag (default: v0.1.0)
  -h, --help           Show this help message and exit
EOF
}

for arg in "$@"; do
  case "$arg" in
    -h|--help)
      usage
      exit 0
      ;;
  esac
done

if [ $# -lt 1 ]; then
  usage >&2
  exit 1
fi

PROJECT_PATH="$1"
shift

APPLY_WM=0
REL_VERSION="v0.1.0"

while [ $# -gt 0 ]; do
  case "$1" in
    --apply-watermarks)
      APPLY_WM=1
      shift
      ;;
    --version)
      if [ $# -lt 2 ] || [ -z "${2:-}" ] || [[ "${2:-}" == --* ]]; then
        echo "Error: --version requires a value (e.g. --version v0.1.0)" >&2
        exit 2
      fi
      REL_VERSION="$2"
      shift 2
      ;;
    *)
      echo "Error: Unknown option: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

OUT_DIR="${TMPDIR:-/tmp}/gitsy_run_$$"
mkdir -p "$OUT_DIR"

echo "==> [1/6] Detecting environment..."
python3 -B "$SKILL_ROOT/scripts/run.py" detect_environment.py --json > "$OUT_DIR/environment.json"

echo "==> [2/6] Running Phase A & B: Project Discovery & Audit..."
python3 -B "$SKILL_ROOT/scripts/run.py" discover_and_audit.py "$PROJECT_PATH" --run-tests --output "$OUT_DIR/audit.json" >/dev/null

echo "==> [3/6] Running Phase C: Security & Hygiene Audit..."
python3 -B "$SKILL_ROOT/scripts/run.py" scan_secrets_and_hygiene.py "$PROJECT_PATH" --fix-gitignore --output "$OUT_DIR/security.json" >/dev/null

if [ "$APPLY_WM" -eq 1 ]; then
  python3 -B "$SKILL_ROOT/scripts/run.py" watermark_audit.py "$PROJECT_PATH" --apply --output "$OUT_DIR/watermarks.json" >/dev/null
else
  python3 -B "$SKILL_ROOT/scripts/run.py" watermark_audit.py "$PROJECT_PATH" --output "$OUT_DIR/watermarks.json" >/dev/null
fi

echo "==> [3.5/6] Checking G1 Security Blockers..."
python3 -B "$SKILL_ROOT/scripts/run.py" quality_gate.py --project "$PROJECT_PATH" --out "$OUT_DIR/quality_gate.json" --soft >/dev/null
if ! python3 -B -c "import json, sys
with open(sys.argv[1], 'r', encoding='utf-8') as f:
    data = json.load(f)
g1 = [g for g in data.get('gates', []) if g.get('id') == 'G1']
if g1 and not g1[0].get('passed', True):
    sys.exit(1)
" "$OUT_DIR/quality_gate.json"; then
  echo "ERROR: G1 security blockers found! Halting pipeline. Inspect: $OUT_DIR/quality_gate.json" >&2
  exit 1
fi

echo "==> [4/6] Running Visual Presentation Engine (SVG Diagrams & Assets)..."
python3 -B "$SKILL_ROOT/scripts/run.py" capture_and_brand.py "$PROJECT_PATH" --audit-json "$OUT_DIR/audit.json" > "$OUT_DIR/visuals.json"

echo "==> [5/6] Preparing Release Artifacts ($REL_VERSION)..."
python3 -B "$SKILL_ROOT/scripts/run.py" prepare_release.py "$PROJECT_PATH" --version "$REL_VERSION" > "$OUT_DIR/release.json"

echo "==> [6/6] Running Final Quality Gate..."
python3 -B "$SKILL_ROOT/scripts/run.py" verify_publication.py "$PROJECT_PATH" --output "$OUT_DIR/verification.json"

echo "GITSY pipeline execution completed. Reports saved in: $OUT_DIR"
