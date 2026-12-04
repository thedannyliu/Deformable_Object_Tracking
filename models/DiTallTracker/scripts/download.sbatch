#!/bin/bash
#SBATCH --job-name=ditalltracker_dl
#SBATCH --account=coc
#SBATCH --qos=coc-ice
#SBATCH --nodes=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=16G
#SBATCH --time=08:00:00
#SBATCH --output=models/DiTallTracker/logs/download_%j.out
# CPU job: downloads ~50 GB (weights, CogVideoX-2B, Kubric 24/56-frame, TAP-Vid-DAVIS).
# Submit from the repo root after the env is built:
#   sbatch models/DiTallTracker/scripts/download.sbatch                       # everything
#   sbatch --export=ALL,WHAT="weights davis" models/DiTallTracker/scripts/download.sbatch
# WHAT: any of "weights cogvideox kubric24 kubric64 davis". KEEP_ARCHIVES=1 keeps the archives.
set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-.}"
if [ ! -f models/DiTallTracker/scripts/download.py ]; then
    echo "Submit from the repository root." >&2
    exit 1
fi
module purge
module load anaconda3
source "$(conda info --base)/etc/profile.d/conda.sh"
conda activate "${ENV_NAME:-ditalltracker}"

WHAT="${WHAT:-weights cogvideox kubric24 kubric64 davis}"
EXTRA=()
[ "${KEEP_ARCHIVES:-0}" = 1 ] && EXTRA+=(--keep_archives)
# shellcheck disable=SC2086
python models/DiTallTracker/scripts/download.py --what $WHAT "${EXTRA[@]}"
