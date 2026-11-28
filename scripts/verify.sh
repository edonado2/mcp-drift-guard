#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

.venv/bin/pytest -q
.venv/bin/ruff check .
npm --prefix web run build
.venv/bin/mcp-drift-guard demo
test -f graphify-out/graph.json

echo "verify: PASS"
