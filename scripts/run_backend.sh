#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."
PYTHONPATH=. ./.venv/bin/python -m uvicorn backend.app.main:app --reload --host 0.0.0.0 --port 8000
