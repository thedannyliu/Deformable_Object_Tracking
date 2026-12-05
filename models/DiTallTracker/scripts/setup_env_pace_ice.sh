#!/bin/bash
# Build the `ditalltracker` conda env: AllTracker's requirements, plus DiTracker's modified
# diffusers fork and its `cotracker` package (for VDMEncoder). Pure pip wheels, no CUDA compile,
# so it runs on a CPU node. Submit it through build_env.sbatch rather than running it on a login node.
#
# Overridable environment variables:
#   CONDA_SH   conda's profile script   (default: $(conda info --base)/etc/profile.d/conda.sh)
#   ENV_NAME   env to create            (default: ditalltracker)
#
# Usage, from the repo root:  bash models/DiTallTracker/scripts/setup_env_pace_ice.sh
set -eo pipefail
REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"
CONDA_SH="${CONDA_SH:-$(conda info --base)/etc/profile.d/conda.sh}"
ENV_NAME="${ENV_NAME:-ditalltracker}"
ALLTRACKER="$REPO_ROOT/models/DiTallTracker"   # our copy of the AllTracker code
DITRACKER="$REPO_ROOT/external/DiTracker"

for d in "$ALLTRACKER" "$DITRACKER"; do
    if [ ! -d "$d" ]; then
        echo "Missing $d. Clone the pinned sources first (see models/DiTallTracker/README.md)." >&2
        exit 1
    fi
done

source "$CONDA_SH"
conda create -y -n "$ENV_NAME" python=3.11 || true
conda activate "$ENV_NAME"
python -m pip install --upgrade pip

# cu124 wheels cover A100 (sm_80), A40 (sm_86) and L40S (sm_89); same torch as the benchmark .venv.
pip install torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124

# AllTracker requirements without the torch packages already installed above (torchaudio is unused).
grep -v -E '^(torch|torchaudio|torchvision)$' "$ALLTRACKER/requirements.txt" > "$REPO_ROOT/models/DiTallTracker/.alltracker_reqs.txt"
pip install -r "$REPO_ROOT/models/DiTallTracker/.alltracker_reqs.txt"
rm -f "$REPO_ROOT/models/DiTallTracker/.alltracker_reqs.txt"

# Hugging Face stack for CogVideoX + LoRA. Pinned below the 5.x / 1.x major releases to stay
# compatible with the diffusers fork (0.34.0.dev0). Do NOT install HF `datasets`: it would shadow
# AllTracker's own top-level `datasets/` package.
pip install "transformers>=4.45.2,<5" "huggingface_hub>=0.27,<1.0" "peft>=0.13" \
    accelerate sentencepiece safetensors hf_transfer einops

# DiTracker's modified diffusers (returns attention Q/K at hooked layers), then its `cotracker`
# package without deps (its requirements pin pytorch_lightning==1.6.0, which conflicts with AllTracker).
pip install -e "$DITRACKER/diffusers"
pip install -e "$DITRACKER" --no-deps

if python -c "import importlib.util, sys; sys.exit(0 if importlib.util.find_spec('datasets') else 1)"; then
    echo "WARNING: Hugging Face 'datasets' is installed and will shadow AllTracker's datasets/ package." >&2
fi

cd "$REPO_ROOT"
PYTHONPATH="$ALLTRACKER" python - <<'PY'
import torch, diffusers, peft, transformers, lightning_fabric
import nets.alltracker
from cotracker.models.core.cotracker.feature_extractor import VDMEncoder
print("torch", torch.__version__, "| diffusers", diffusers.__version__, "| peft", peft.__version__,
      "| transformers", transformers.__version__)
PY
echo SETUP_DONE
