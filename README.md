# Deformable Object Tracking

Benchmark material-point tracking through deformation, folding, occlusion and
reappearance. Dataset adapters, tracker inference and independent evaluation are
packaged behind one command.

## First-time setup

Python 3.10 and a CUDA GPU are required for inference. Run from the repository root:

```sh
bash scripts/setup_tracking.sh
source .venv/bin/activate
python scripts/tracking.py setup-model
```

This installs the environment, fetches the pinned CoTracker3 source and verifies
the released checkpoint against the benchmark SHA256. Other trackers are described
in [setup and usage](docs/USAGE.md).

## Run everything once

For a prepared clip containing RGB, frozen queries and independent GT:

```sh
python scripts/tracking.py run --clip data/prepared/YOUR_CLIP \
  --output results/my_run --overlays
```

Or start with a local released RoboTAP file; this command also prepares the data:

```sh
python scripts/tracking.py run --dataset robotap \
  --source data/robotap/robotap_split0.pkl --names YOUR_RELEASED_CLIP_NAME \
  --output results/my_run --overlays
```

The default model is CoTracker3 online. Add `--model alltracker` for another
installed model, or use `run --plan configs/my_benchmark.json` for multiple clips
and models with fixed development/heldout splits. Use a new output path per run.

Results: `results/my_run/evaluation/metrics.json`; videos:
`results/my_run/evaluation/overlays/`. Plans, per-model logs, predictions and
provenance are saved alongside them. No separate eval command is needed.

## Read next

- [Detailed setup, data sources and commands](docs/USAGE.md)
- [Key functions and package structure](docs/CODEBASE.md)
- [VR-Folding results: 96 held-out assets, six models, tables and video](docs/experiments/2026-10-28-vr-fair100/RESULTS.md)
- [IWS boundary](docs/IWS_SCOPE.md): separate work, outside this tracking release.

`scripts/` contains only setup, the public CLI and a clean-export helper. Model,
data and evaluation implementations live in `tracking_benchmark/`. Raw data,
weights, external repositories, local notes and agent files stay outside Git.
Third-party models and datasets retain their original licenses. Metrics on custom
query subsets are not official full-benchmark leaderboard results.

## DiTracker -> AllTracker Integration

Work in progress: reproducing [DiTracker](https://cvlab-kaist.github.io/DiTracker/)
([arXiv 2512.20606](https://arxiv.org/abs/2512.20606)), which feeds matching costs from a
frozen, LoRA-adapted video diffusion transformer (CogVideoX-2B, attention Q/K at layer 17,
head 2) into a tracking head, using the
[AllTracker](https://github.com/aharley/alltracker) head
([arXiv 2506.07310](https://arxiv.org/abs/2506.07310)) instead of CoTracker3.
The environment, download, training and evaluation steps are in
[models/DiTallTracker/README.md](models/DiTallTracker/README.md), and the design is in
[.claude/claude_plans/DiTallTracker_integration.md](.claude/claude_plans/DiTallTracker_integration.md).
The env and download scripts exist; the model and training code does not yet.

### Downloads

Both upstream repositories are pinned in `configs/trackers.json` and live in the
git-ignored `external/` directory. From the repository root:

```sh
git clone https://github.com/aharley/alltracker.git external/alltracker
git -C external/alltracker checkout e7553135e7b361590dbccd10e2b274b024f41cd6

git clone https://github.com/cvlab-kaist/DiTracker.git external/DiTracker
git -C external/DiTracker checkout 54fe2978e94300ad1c0f4ede7e4fad0f4d317327
```

If `external/alltracker` already exists from the benchmark setup, it is the same commit.
The DiTracker clone includes its released weights in `external/DiTracker/checkpoint/`
(`model.pth`, ~98 MB, and `pytorch_lora_weights.safetensors`, ~69 MB).

Weights, CogVideoX-2B, Kubric and TAP-Vid-DAVIS are fetched by a Slurm job; see
[Download weights and data](models/DiTallTracker/README.md#4-download-weights-and-data).

### Environment Setup

See [Environment Setup](models/DiTallTracker/README.md#environment-setup): one conda env,
`ditalltracker`, built by `models/DiTallTracker/scripts/build_env.sbatch`.

### Training

Not implemented yet (Phase 2); planned commands are in
[Training Scripts](models/DiTallTracker/README.md#training-scripts).

### Evaluation

DAVIS and Kubric: see [Evaluation](models/DiTallTracker/README.md#evaluation).

VR-Folding, directly comparable with the published systems and Danny's team runs (same 192 clips, scorer
and averaging; each checkpoint at 512 px, bilinearly upsampled, and at native 256 px):

```sh
cp configs/ditalltracker_models.example.json configs/ditalltracker_models.json   # one key per checkpoint
sbatch models/DiTallTracker/scripts/eval_vr_folding_512.sbatch quick_dit
sbatch models/DiTallTracker/scripts/eval_vr_folding_256.sbatch quick_dit
```

Tables are written to `results/vr_fair100_rebuild/extra_report/RESULTS.md`. Protocol, checks and the upsampling
scheme are in [docs/experiments/2026-12-17-vr-fair100-ditalltracker](docs/experiments/2026-12-17-vr-fair100-ditalltracker/README.md).

### Visualization

Not started.

## Moving to another cluster (SkyNet)

Git holds the code and docs. Everything else is listed below, with sizes measured on PACE ICE
on 2026-12-17. Only about 6.3 GB of it exists nowhere else. The rest is public, can be
re-downloaded, or is an environment that is rebuilt. Placeholders: `<gt_user>` is your GT
username, `<hf_user>` is your Hugging Face username, and `$SKY` is your directory in SkyNet lab
storage, e.g. `/srv/<lab>/<flash>/<gt_user>`. Do not use your SkyNet home directory: it is about 30 GB
([SkyNet wiki](https://github.com/GeorgiaTechSkynet/userWiki)).

### What is not in Git

**Only copy is here: back up or copy these.**

| Path | Size | What | How to move |
|---|---|---|---|
| `checkpoints/ditalltracker/` | 5.1 GB | Trained runs (`quick_dit`, `quick_control`, `lora_8h`, `lr_search`) with TensorBoard logs | Hugging Face (step 1), and/or rsync (step 3) |
| `data/DOT/C01-10.zip` | 803 MB | DOT release. Third-party; the [Dataverse](https://dataverse.orc.gmu.edu/dataset.xhtml?persistentId=doi:10.13021/orc2020/XXLVXM) download is manual | rsync |
| `results/dot_C01/` | 386 MB | Benchmark run output (re-creatable, see [docs/USAGE.md](docs/USAGE.md#raw-dot-release)) | rsync |
| `checkpoints/cogvideox-2b/empty_prompt_embedding.pt` | 1.8 MB | Cache; re-created on first use, which loads the 9.5 GB T5 on a GPU | Hugging Face or rsync |
| `models/DiTallTracker/logs/` | 0.6 MB | Slurm logs; `analysis/collect_eval.py` reads the scores from them | Hugging Face or rsync |
| `models/DiTallTracker/analysis/results/` | 24 KB | Evaluation tables | Hugging Face or rsync |
| `data/vr_fair_20261028/` (`prepared/`, `quality/`, `team_runs/`) | 1.6 GB | VR-Folding benchmark clips and Danny's team-run predictions, copied from his ICE shared folder. Needed for the [VR-Folding evaluation](docs/experiments/2026-12-17-vr-fair100-ditalltracker/README.md); the clips can also be re-rendered from the public dataset and checked against committed hashes | rsync |
| `tracking_benchmark/campaigns/dot_visualize.py`, `tracking_benchmark/templates/clip_viewer.html` | 28 KB | Code that the allow-list `.gitignore` leaves out | Commit to Git, or rsync |

**Public: re-download on the new cluster (step 5).**

| Path | Size | Source | Command |
|---|---|---|---|
| `checkpoints/cogvideox-2b/` | 13 GB | [zai-org/CogVideoX-2b](https://huggingface.co/zai-org/CogVideoX-2b) | `download.py --what cogvideox` |
| `checkpoints/alltracker.pth`, `alltracker_kub.pth` | 126 MB | [aharley/alltracker](https://huggingface.co/aharley/alltracker) | `download.py --what weights` |
| `checkpoints/scaled_online.pth`, `external/co-tracker/` | 200 MB | Pinned in `configs/trackers.json` | `python scripts/tracking.py setup-model` |
| `data/alltracker/kubric_au/` | 11 GB | [aharley/alltracker_data](https://huggingface.co/datasets/aharley/alltracker_data) | `download.py --what kubric24` |
| `data/tapvid_davis/` | 2.4 GB | DeepMind TAP-Vid | `download.py --what davis` |
| `data/robotap/` | 5.8 GB | DeepMind RoboTAP split0 | `python scripts/tracking.py download` |
| `external/alltracker/`, `external/DiTracker/` | 715 MB | GitHub, pinned | `git clone` commands under [Downloads](#downloads) |
| `models/DiTallTracker/demo_video/monkey.mp4` | 9 MB | Dropbox | `download_video.sh` |
| CoTracker3 Kubric, outside the repo at `/storage/ice-shared/cs8803dml/Deformable-Tracking/data/CoTracker3_Kubric/train` | 219 GB (160 GB of archives) | [facebook/CoTracker3_Kubric](https://huggingface.co/datasets/facebook/CoTracker3_Kubric), archives `0000`–`0499` | Step 6 |

**Rebuild, do not copy (step 4):** `.venv/` (5.7 GB), the `ditalltracker` conda env (6.8 GB, in
`~/.conda/envs/`), and every `__pycache__/`.

### 1. On PACE ICE: back up the trained checkpoints to Hugging Face

This is an off-cluster copy that remains after the ICE account ends. The repo is private and 5.1 GB,
well under the 100 GB of private storage on a free account
([Hub storage limits](https://huggingface.co/docs/hub/storage-limits)).

```sh
source .venv/bin/activate            # has the `hf` CLI
hf auth whoami                       # if not logged in: hf auth login (needs a write token)
REPO=<hf_user>/ditalltracker-checkpoints
hf upload $REPO checkpoints/ditalltracker checkpoints/ditalltracker --private   # creates the private repo
hf upload $REPO checkpoints/cogvideox-2b/empty_prompt_embedding.pt checkpoints/cogvideox-2b/empty_prompt_embedding.pt
hf upload $REPO models/DiTallTracker/logs models/DiTallTracker/logs
hf upload $REPO models/DiTallTracker/analysis/results models/DiTallTracker/analysis/results
```

Paths in the Hugging Face repo match the paths here, so a single `hf download` in step 3 puts every
file back in place. If an upload is interrupted, re-run the same command and it resumes. To skip the
nine LR-search trial weights (2.9 GB), add `--exclude "lr_search/**/*.pth"` to the first upload.

### 2. On SkyNet: clone into lab storage

```sh
ssh <gt_user>@sky1.cc.gatech.edu
export HF_HOME=$SKY/.cache/huggingface PIP_CACHE_DIR=$SKY/.cache/pip   # keep caches out of home
cd $SKY
git clone git@github.com:thedannyliu/Deformable_Object_Tracking.git && cd Deformable_Object_Tracking
git checkout <your branch>
```

Then run the two `git clone`/`checkout` pairs under [Downloads](#downloads) for `external/`.

### 3. Copy the files that exist only on ICE

**A. Direct rsync from ICE (while you still have ICE access).** ICE nodes can reach `sky1` on port 22
(checked on 2026-12-17). First run `ssh-copy-id <gt_user>@sky1.cc.gatech.edu` once on ICE. Then, from
the repo root on ICE:

```sh
DEST=<gt_user>@sky1.cc.gatech.edu:$SKY/Deformable_Object_Tracking/   # write $SKY out in full
rsync -ahR --info=progress2 \
  checkpoints/ditalltracker checkpoints/cogvideox-2b/empty_prompt_embedding.pt \
  data/DOT data/vr_fair_20261028 \
  results models/DiTallTracker/logs models/DiTallTracker/analysis/results \
  tracking_benchmark/campaigns/dot_visualize.py tracking_benchmark/templates/clip_viewer.html \
  "$DEST"
```

`-R` keeps the relative paths. Re-run the command to resume. To skip step 5 entirely, copy all of
`checkpoints data external results` the same way (about 39 GB, with `--exclude __pycache__`).

**B. ICE access is gone.** Run `hf download <hf_user>/ditalltracker-checkpoints --local-dir .` from
the repo root to restore everything uploaded in step 1. Download DOT again from Dataverse and
re-run `results/dot_C01` (see [docs/USAGE.md](docs/USAGE.md#raw-dot-release)).

### 4. Rebuild the environments

Install Miniconda under `$SKY`, not in home. Both setup scripts are plain bash and do not need
PACE modules. Run them on a compute node (`srun ... --pty bash`; the SkyNet wiki has the
account and partition names) because head nodes are for light work only.

```sh
bash models/DiTallTracker/scripts/setup_env_pace_ice.sh    # `ditalltracker` env; ends with SETUP_DONE
conda create -y -n py310 python=3.10 && conda activate py310
bash scripts/setup_tracking.sh                              # .venv (needs python3.10 on PATH)
```

Both environments install `torch==2.6.0+cu124`, which needs a driver that `nvidia-smi` reports as
CUDA 12.x. The old SkyNet wiki says the cluster was on CUDA 11.2 drivers. Check a GPU node before
building; if it is still 11.x, the torch version has to change.

### 5. Re-download public weights and data

```sh
conda activate ditalltracker
python models/DiTallTracker/scripts/download.py --what weights cogvideox kubric24 davis   # ~27 GB
source .venv/bin/activate
python scripts/tracking.py setup-model      # external/co-tracker + checkpoints/scaled_online.pth
python scripts/tracking.py download         # data/robotap (5.8 GB)
(cd models/DiTallTracker/demo_video && bash download_video.sh)
```

### 6. CoTracker3 Kubric (219 GB, outside the repo)

`train_kubric_frac.py`, `eval_ditalltracker.py --data kubric_val` and the LR search read it.
Ask the team whether a SkyNet copy already exists before you download it again. Otherwise:

```sh
KUB=$SKY/data/CoTracker3_Kubric
hf download facebook/CoTracker3_Kubric --repo-type dataset \
  --include "0[0-4][0-9][0-9].tar.gz" --local-dir $KUB/archives        # 500 archives, 160 GB
mkdir -p $KUB/train
for f in $KUB/archives/*.tar.gz; do tar xzf "$f" -C $KUB/train && rm "$f"; done   # -> train/0000/...
export COTRACKER_KUBRIC_ROOT=$KUB/train    # read by models/DiTallTracker/datasets/cotracker_kubric_dataset.py
```

You can also rsync the shared ICE copy directly; it takes more transfer time but no extraction.

### 7. Adapt the Slurm scripts

The `.sbatch` files and the `training_scripts/*.sh` files under `models/` use PACE ICE settings:
`--account=coc --qos=coc-ice`, `module load anaconda3`, and `--gres=gpu:l40s:N` GPU requests. On SkyNet,
replace these with your lab's account, partition and QoS, a GPU `--constraint`, and
`source $SKY/miniconda3/etc/profile.d/conda.sh`. Also export `COTRACKER_KUBRIC_ROOT` in the
scripts that train or evaluate on CoTracker3 Kubric.
