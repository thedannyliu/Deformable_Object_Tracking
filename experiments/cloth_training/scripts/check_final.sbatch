#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
"${CLOTH_CPU_PYTHON:-python3}" scripts/check_official_loader.py --ids 0249 0488 0499 --seq-len 120 --expected-count 500
"${CLOTH_CPU_PYTHON:-python3}" scripts/finalize_project.py
