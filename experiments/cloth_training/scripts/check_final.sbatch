#!/bin/bash
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
/storage/ice1/2/9/eliu354/Projects/mu_zero_tracking_audit/.venv/bin/python /storage/ice1/2/9/eliu354/Projects/Deformable-Tracking/scripts/check_official_loader.py --ids 0249 0488 0499 --seq-len 120 --expected-count 500
/storage/ice1/2/9/eliu354/Projects/Deformable-Tracking/.venv/bin/python /storage/ice1/2/9/eliu354/Projects/Deformable-Tracking/scripts/finalize_project.py
