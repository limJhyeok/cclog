#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

echo "=== Running tests with coverage ==="
uv run pytest -v \
  --cov=hooks \
  --cov-report=term-missing \
  --cov-report=html:htmlcov \
  "$@"

echo ""
echo "HTML report: htmlcov/index.html"
