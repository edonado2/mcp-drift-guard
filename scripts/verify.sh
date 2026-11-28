#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

.venv/bin/pytest -q
.venv/bin/ruff check .
npm --prefix web run build
.venv/bin/mcp-drift-guard demo
if command -v graphify >/dev/null 2>&1; then
  if [ ! -f graphify-out/graph.json ]; then
    graphify . --no-viz --code-only --force >/dev/null
  fi
  test -f graphify-out/graph.json
else
  echo "verify: graphify unavailable, skipped architecture map check"
fi

echo "verify: PASS"
