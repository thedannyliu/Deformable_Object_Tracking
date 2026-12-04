#!/bin/bash
#SBATCH --job-name=ditalltracker_env
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=32G
#SBATCH --time=02:00:00
#SBATCH --output=models/DiTallTracker/logs/build_env_%j.out
# CPU-only build (pip wheels, nothing compiled; no GPU needed).
# Submit from the repo root:
#   mkdir -p models/DiTallTracker/logs && sbatch models/DiTallTracker/scripts/build_env.sbatch
set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-.}"
if [ ! -f models/DiTallTracker/scripts/setup_env_pace_ice.sh ]; then
    echo "Submit from the repository root." >&2
    exit 1
fi
# The default PACE modules leak spack compiler paths into conda; start from a clean module set.
module purge
module load anaconda3
unset CC CXX F77 FC MPICC MPICXX MPIF77 MPIF90 CPATH LIBRARY_PATH CMAKE_PREFIX_PATH PKG_CONFIG_PATH
bash models/DiTallTracker/scripts/setup_env_pace_ice.sh
