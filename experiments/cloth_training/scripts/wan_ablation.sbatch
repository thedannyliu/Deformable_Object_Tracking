#!/bin/bash
#SBATCH --job-name=wan-ablation
#SBATCH --partition=coc-gpu,ice-gpu,ice-bw-gpu
#SBATCH --constraint=gpu-a100|gpu-l40s|gpu-rtxpro-blackwell
#SBATCH --gres=gpu:1
#SBATCH --cpus-per-task=2
#SBATCH --mem=32G
#SBATCH --time=03:00:00
#SBATCH --output=logs/wan-ablation-%j.log
set -euo pipefail
cd /storage/ice1/2/9/eliu354/Projects/Deformable-Tracking
export PATH=/opt/slurm/current/bin:$PATH OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1
py=../WM/.venv-wan/bin/python
if [[ $1 == relay ]]; then
    gpu=$2
    shift 2
    exec srun --jobid="$gpu" --overlap -N1 -n1 -c2 --mem=32G /bin/bash scripts/wan_ablation.sbatch "$@"
fi
if [[ $1 == training ]]; then
    for arm in fixed adapt; do
        "$py" -u scripts/train_domain_comparison.py vr --until 992 --vr-lora-policy "$arm"
    done
fi
exec "$py" -u scripts/wan_ablation.py "$@"
