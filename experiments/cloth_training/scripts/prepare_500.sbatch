#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
exec /storage/ice1/2/9/eliu354/Projects/Deformable-Tracking/.venv/bin/python /storage/ice1/2/9/eliu354/Projects/Deformable-Tracking/scripts/prepare_kubric.py --limit 500 --workers 4
