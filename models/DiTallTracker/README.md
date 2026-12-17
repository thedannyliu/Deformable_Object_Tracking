# DiTallTracker

DiTallTracker adds a second matching cost to AllTracker. A 1×1 convolution projects the cost computed from CogVideoX-2B attention queries and keys (layer 17, head 2) into the tracker's update network. The adapter starts at zero, so the initial predictions match the released AllTracker.

## Train the matched pair

From the repository root, clone the pinned external sources and build the Conda environment. The training and evaluation scripts require CUDA.

```sh
SKIP_WEIGHTS=1 bash migration/restore_untracked.sh
bash models/DiTallTracker/scripts/setup_env_pace_ice.sh
conda activate ditalltracker
python models/DiTallTracker/scripts/download.py --what weights cogvideox kubric24 davis
```

The [matched training script](training/training_scripts/train_quick.sh) runs 2,000 Kubric updates each with and without released DiTracker features. Submit it from the repository root on Slurm, adjusting the account and partition for your cluster.

```sh
mkdir -p models/DiTallTracker/logs
sbatch models/DiTallTracker/training/training_scripts/train_quick.sh
```

## Evaluate on VR-Folding

Point the [checkpoint configuration](../../configs/ditalltracker_models.json) at the trained weights and provide the [prepared benchmark clips](../../docs/experiments/2026-12-17-vr-fair100-ditalltracker/README.md). Run the following on a GPU, once for each checkpoint:

```sh
bash models/DiTallTracker/scripts/eval_vr_folding.sh quick_control 256
bash models/DiTallTracker/scripts/eval_vr_folding.sh quick_dit 256
```

The [joint-LoRA training script](training/training_scripts/train_lora_8h.sh) implements the separate 5,925-step configuration. See the [model](ditalltracker/net.py) and [upstream AllTracker license](LICENSE).
