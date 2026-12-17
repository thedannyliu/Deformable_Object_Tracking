#!/bin/bash
#SBATCH --job-name=vr_fair_rebuild
#SBATCH --partition=hays-lab
#SBATCH --account=hays-lab
#SBATCH --qos=short
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=16
#SBATCH --mem=64G
#SBATCH --time=03:00:00
#SBATCH --output=results/vr_fair_rebuild_%j.out
# Rebuild the 100-asset VR-Folding cohort (CPU only) and check it against the published hashes.
# From the repo root, once:  conda create -n vr-prep python=3.10 && conda run -n vr-prep pip install -r requirements-vr-prep.txt
# Then:                      mkdir -p results && sbatch tracking_benchmark/campaigns/vr_fair_rebuild.sbatch [extra driver args]
# Resumable: finished assets are cached under data/vr_fair_20261028/, so resubmit after a timeout.
set -eo pipefail
cd "${SLURM_SUBMIT_DIR:-.}"
source "$(conda info --base 2>/dev/null || echo /coc/flash5/rshi46/miniconda3)/etc/profile.d/conda.sh"
conda activate vr-prep
python -m tracking_benchmark.campaigns.vr_fair_rebuild --workers "${SLURM_CPUS_PER_TASK:-16}" --retry-failed "$@"
