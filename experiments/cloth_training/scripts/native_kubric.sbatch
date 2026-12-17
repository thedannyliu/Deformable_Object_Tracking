#!/bin/bash
#SBATCH --job-name=native-kubric
#SBATCH --partition=coc-gpu,ice-gpu,ice-bw-gpu
#SBATCH --gres=gpu:1
#SBATCH --constraint=gpu-l40s|gpu-a100|gpu-rtxpro-blackwell
#SBATCH --cpus-per-task=2
#SBATCH --mem=40G
#SBATCH --time=12:00:00
#SBATCH --requeue
#SBATCH --output=logs/native-kubric-%j.log
set -euo pipefail
export PATH=/opt/slurm/current/bin:$PATH
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
py="${CLOTH_PYTHON:-python3}"
out="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"/results/native_alltracker_matched
if [[ ${1:-} == relay ]]; then
    exec srun --jobid="${2:?GPU allocation}" --overlap -N1 -n1 -c2 --mem=32G \
        /bin/bash scripts/native_kubric.sbatch allocated
fi
if [[ ${1:-} == eval-domain ]]; then
    exec "$py" -u scripts/native_alltracker_eval.py "$3" --domain "$2"
fi
if [[ ${1:-} == eval ]]; then
    exec "$py" -u scripts/native_alltracker_eval.py "$2" --domain kubric
fi
end=$(scontrol show job -o "$SLURM_JOB_ID" | tr ' ' '\n' | sed -n 's/^EndTime=//p')
for step in 992 25600; do
    if [[ ! -s "$out/kubric/step_$step.pt" ]]; then
        seconds=$(( $(date -d "$end" +%s) - $(date +%s) - 240 ))
        if ((seconds > 90)); then
            "$py" -u scripts/train_domain_comparison.py kubric --native --until "$step" --seconds "$seconds"
        fi
        if [[ ! -s "$out/kubric/step_$step.pt" ]]; then
            if [[ ${1:-} == allocated ]]; then exit 0; fi
            scontrol requeue "$SLURM_JOB_ID" || sbatch --parsable scripts/native_kubric.sbatch
            exit 0
        fi
    fi
    if [[ ! -s "$out/score_kubric_$step/summary.md" && -z "$(squeue --me -h -n "nk-e$step" -o '%i')" ]]; then
        sbatch --parsable --time=01:00:00 --job-name="nk-e$step" scripts/native_kubric.sbatch eval "$step"
    fi
done
