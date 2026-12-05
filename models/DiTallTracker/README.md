# DiTallTracker README

Integrating DiTracker ideas into AllTracker. This feeds the matching cost from a frozen,
LoRA-adapted CogVideoX-2B into the dense AllTracker head. The head is fine-tuned from the
released AllTracker weights.

- Papers: [DiTracker](https://arxiv.org/abs/2512.20606) ([project](https://cvlab-kaist.github.io/DiTracker/)),
  [AllTracker](https://arxiv.org/abs/2506.07310).
- Design, findings and phases: [.claude/claude_plans/DiTallTracker_integration.md](../../.claude/claude_plans/DiTallTracker_integration.md).

Status: environment and download scripts are ready. Training and evaluation code is
Phase 2 and not yet written; the commands for it below are marked **(P2)**.

Run every command from the repository root.

## Environment Setup

### Rachel: PACE Ice

- these are the commands I actually ran for the environment setup:

```bash
conda clean --all
unset CC CXX F77 FC MPICC MPICXX MPIF77 MPIF90 CPATH LIBRARY_PATH CMAKE_PREFIX_PATH PKG_CONFIG_PATH
export PIP_NO_CACHE_DIR=1
bash models/DiTallTracker/scripts/setup_env_pace_ice.sh
# activate newly created environment
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PYTHONPATH
```

- download data

```bash
export HF_HOME=/tmp/$USER/hf
python models/DiTallTracker/scripts/download.py --what weights cogvideox kubric24 davis
```

### 1. Clone the pinned upstream sources

Both repos are pinned in `configs/trackers.json` and live in git-ignored `external/`. DiTallTracker uses
its own copy of AllTracker's code, in this folder ([upstream README](README_alltracker.md)). The unmodified clone in
`external/alltracker` is for the benchmark's AllTracker baseline.

```sh
git clone https://github.com/aharley/alltracker.git external/alltracker
git -C external/alltracker checkout e7553135e7b361590dbccd10e2b274b024f41cd6
git clone https://github.com/cvlab-kaist/DiTracker.git external/DiTracker
git -C external/DiTracker checkout 54fe2978e94300ad1c0f4ede7e4fad0f4d317327
```

### 2. Build the conda env

This builds the `ditalltracker` env as a CPU Slurm job; no GPU is needed, since nothing is
compiled. It installs Python 3.11 and torch 2.6.0 (CUDA 12.4), AllTracker's requirements,
DiTracker's modified `diffusers`, and `transformers` and `peft`. At the end it checks that
`nets.alltracker` and `VDMEncoder` import.

```sh
mkdir -p models/DiTallTracker/logs
sbatch models/DiTallTracker/scripts/build_env.sbatch
tail -f models/DiTallTracker/logs/build_env_<jobid>.out     # ends with SETUP_DONE
```

The default account and QoS are `coc` / `coc-ice`. Override them at submit time if yours
differ, for example `sbatch -A <account> -q <qos> ...`.

### 3. Activate

```sh
module load anaconda3
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PYTHONPATH     # AllTracker's nets/, datasets/, utils/
```

Don't `pip install datasets` (Hugging Face) into this env. It shadows AllTracker's own
`datasets/` package.

### 4. Download weights and data

This is a CPU Slurm job, about 50 GB in total. It skips anything already present and deletes
archives after extracting them.

```sh
sbatch models/DiTallTracker/scripts/download.sbatch                                   # everything
sbatch --export=ALL,WHAT="weights davis" models/DiTallTracker/scripts/download.sbatch # a subset
```

| `WHAT` item | Destination                                                                                       | Size       |
| ----------- | ------------------------------------------------------------------------------------------------- | ---------- |
| `weights`   | `checkpoints/alltracker.pth`, `checkpoints/alltracker_kub.pth`                                    | 66 MB each |
| `cogvideox` | `checkpoints/cogvideox-2b/` ([zai-org/CogVideoX-2b](https://huggingface.co/zai-org/CogVideoX-2b)) | ~14 GB     |
| `kubric24`  | `data/alltracker/kubric_au/` (24-frame Kubric)                                                    | ~8 GB      |
| `kubric64`  | `data/alltracker/ce64/kublong/` (56-frame Kubric)                                                 | ~27 GB     |
| `davis`     | `data/tapvid_davis/tapvid_davis.pkl`                                                              | small      |

The Kubric archives come from
[aharley/alltracker_data](https://huggingface.co/datasets/aharley/alltracker_data) and DAVIS
from [TAP-Vid](https://github.com/google-deepmind/tapnet/tree/main/tapnet/tapvid). The job
fails with a list of paths if an archive unpacks to a different layout than expected.

The DiTracker reference weights are already in `external/DiTracker/checkpoint/`.

### 5. GPU smoke test (P1)

Start an interactive L40S session:

```sh
salloc -A coc -q coc-ice -p coc-gpu --gres=gpu:l40s:1 -c 8 --mem=64G -t 01:00:00
```

Then, on the GPU node, after activating (step 3):

```sh
cd models/DiTallTracker && (cd demo_video && sh download_video.sh) && \
  python demo.py --mp4_path ./demo_video/monkey.mp4 && cd ../..
```

## Training Scripts

**(P2: not implemented yet.)** `train_ditalltracker.py` will be a copy of AllTracker's
`train_stage1.py`, with the DiT cost branch added and the weights initialised from
`checkpoints/alltracker.pth`. It is launched through `models/DiTallTracker/scripts/train.sbatch`.

The default GPU is L40S 48 GB. To use another GPU, pass `--gres` at submit time; it overrides
the `#SBATCH` line in the script. All three GPU types are on `coc-gpu`. Add `-p ice-gpu` to use
that partition instead.

```sh
# L40S (default)
sbatch models/DiTallTracker/scripts/train.sbatch
# A40 (48 GB, slower)
sbatch --gres=gpu:a40:1 models/DiTallTracker/scripts/train.sbatch
# A100
sbatch --gres=gpu:a100:1 models/DiTallTracker/scripts/train.sbatch

# Short debug run on 1 GPU
sbatch --export=ALL,MAX_STEPS=200,EXP=debug models/DiTallTracker/scripts/train.sbatch
# Two GPUs (GPUS must match the --gres count)
sbatch --gres=gpu:l40s:2 --export=ALL,GPUS=2 models/DiTallTracker/scripts/train.sbatch
```

Planned defaults: 50k steps on `kubric_au` and `ce64/kublong`, bf16, LoRA r=128 / α=64 on
CogVideoX-2B blocks 0–17, and query/key taken from layer 17, head 2. Learning rates are 1e-5
for the pretrained AllTracker weights and 1e-4 for LoRA and the new cost branch. Checkpoints
go to `checkpoints/ditalltracker/<EXP>/`.

## Evaluation

**(P2: not implemented yet.)** `eval_ditalltracker.py` will be a copy of AllTracker's
`test_dense_on_sparse.py`.

```sh
sbatch --export=ALL,CKPT=checkpoints/ditalltracker/<EXP> models/DiTallTracker/scripts/eval.sbatch
```

The default evaluation runs DAVIS (`--dname dav --dataset_root data`). Baselines on the same
split are `checkpoints/alltracker.pth`, `checkpoints/alltracker_kub.pth` (Kubric-only), and
DiTracker's released CoTracker3-head model.
