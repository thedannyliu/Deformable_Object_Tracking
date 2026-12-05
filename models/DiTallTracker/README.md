# DiTallTracker README

Integrating DiTracker ideas into AllTracker. This feeds the matching cost from a frozen,
LoRA-adapted CogVideoX-2B into the dense AllTracker head. The head is fine-tuned from the
released AllTracker weights.

- Papers: [DiTracker](https://arxiv.org/abs/2512.20606) ([project](https://cvlab-kaist.github.io/DiTracker/)),
  [AllTracker](https://arxiv.org/abs/2506.07310).
- Design, findings and phases: [.claude/claude_plans/DiTallTracker_integration.md](../../.claude/claude_plans/DiTallTracker_integration.md).

Status: the model, training and evaluation code are written and tested on short runs. The first real
experiment is `train_quick.sh` (see [Training Scripts](#training-scripts)).

| Code in `ditalltracker/` | What it does |
|---|---|
| `dit_features.py` | Frozen CogVideoX-2B + LoRA; returns Q and K features |
| `net.py` | AllTracker with the extra Q·K matching cost |
| `cogvideox_transformer.py` | DiTracker's modified CogVideoX transformer, copied here |
| `train_ditalltracker.py`, `eval_ditalltracker.py` | Training and DAVIS evaluation |
| `corruptions.py` | Image corruptions for corrupted DAVIS |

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

Run these from the repo root. Each is one experiment; logs go to `models/DiTallTracker/logs/`, checkpoints to
`checkpoints/ditalltracker/<experiment>/`. A run that hits its time limit resumes when you submit it again.

```sh
T=models/DiTallTracker/training/training_scripts
sbatch $T/train_quick.sh     # 1 GPU, 5 h: do the Q/K features help? Start here
sbatch $T/train_24f_1gpu.sh  # 1 GPU, 24-frame clips, 50k steps, about 4 jobs
sbatch $T/train.sh           # 2 GPUs, 24- and 56-frame clips, 50k steps, about 8 jobs
```

`train_quick.sh` fine-tunes AllTracker for 2,000 steps with and without the Q/K features, then scores both, plus the
released AllTracker, on DAVIS. `train.sh` also needs the 56-frame Kubric clips (`--what kubric64` in step 4).

Each script defaults to an L40S; add `--gres=gpu:a40:1` or `--gres=gpu:a100:1` to use another GPU.

## Evaluation

Scores any checkpoint file or run folder on TAP-Vid-DAVIS, clean and with 4 corruptions at severity 2.

```sh
sbatch models/DiTallTracker/scripts/eval.sbatch checkpoints/alltracker_kub.pth checkpoints/ditalltracker/quick_dit
```
