#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export DEMO_FALLBACK="${DEMO_FALLBACK:-1}"
export PYTHONDONTWRITEBYTECODE=1
if [ ! -x backend/.venv/bin/python ]; then
    uv venv --offline backend/.venv --python python3.12
    uv pip install --offline --python backend/.venv/bin/python -r requirements.txt
fi
exec backend/.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port "${PORT:-8762}"
