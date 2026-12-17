#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
exec "${CLOTH_CPU_PYTHON:-python3}" scripts/prepare_kubric.py --limit 500 --workers 4
