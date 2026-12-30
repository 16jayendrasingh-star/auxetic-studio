#!/usr/bin/env bash
# Run from the project root after uv sync --locked.
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MPLBACKEND=Agg
if [[ -f SHA256SUMS ]]; then
    sha256sum --check --quiet SHA256SUMS
fi
uv --version
uv sync --locked --check --offline --no-cache
.venv/bin/python --version
node --version
node --test tests/*.test.mjs
node scripts/benchmark-uncertainty.mjs | cmp - docs/benchmark-uncertainty.csv
.venv/bin/python -m pytest -q
.venv/bin/python -m pytest -q tests/replay.py
