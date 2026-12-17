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

Git holds the code and docs. [migration/pack_untracked.sh](migration/pack_untracked.sh) sorts every
other file into four groups, and [migration/restore_untracked.sh](migration/restore_untracked.sh) puts
them back into a fresh clone. Sizes were measured on PACE ICE on 2026-12-17. Placeholders: `<gt_user>` is
your GT username, `<hf_user>` is your Hugging Face username, and `$SKY` is your directory in SkyNet lab
storage. For hays-lab that is `/srv/hays-lab/scratch/<gt_user>`. Do not use your SkyNet home directory:
it is about 30 GB ([SkyNet wiki](https://github.com/GeorgiaTechSkynet/userWiki)).

### What is not in Git, and how each part moves

| Group | Paths | Size | Route |
|---|---|---|---|
| Trained weights (only copy) | `checkpoints/ditalltracker/` (`quick_dit`, `quick_control`, `lora_8h`, `lr_search`, with TensorBoard logs) | 5.4 GB | Private Hugging Face model repo `<hf_user>/ditalltracker-checkpoints` |
| Small files (only copy) | `data/vr_fair_20261028/team_runs/` + `quality/` (Danny's team-run predictions, from his ICE shared folder); `results/vr_fair100_rebuild/`; `results/dot_C01/` except `data/`; `models/DiTallTracker/logs/` (`analysis/collect_eval.py` reads scores from them) and `analysis/results/`; `checkpoints/cogvideox-2b/empty_prompt_embedding.pt`; `configs/ditalltracker_models.json`; `tracking_benchmark/campaigns/dot_visualize.py` and `tracking_benchmark/templates/clip_viewer.html` (code that the allow-list `.gitignore` leaves out) | 70 MB, 4,760 files (46 MB as `.tar.gz`) | One tarball in the private Hugging Face dataset repo `<hf_user>/deformable-tracking-untracked` |
| Large data, not re-hosted | `data/DOT/C01-10.zip` (third-party; manual [Dataverse](https://dataverse.orc.gmu.edu/dataset.xhtml?persistentId=doi:10.13021/orc2020/XXLVXM) download); `data/vr_fair_20261028/prepared/` (VR-Folding clips; can be re-rendered with `vr_fair_rebuild.sbatch` and checked against committed hashes); `results/dot_C01/data/` (re-created by the DOT run, see [docs/USAGE.md](docs/USAGE.md#raw-dot-release)) | 3.3 GB | `rsync` from ICE to SkyNet |
| Public: re-download | see the table below | ~35 GB | Download commands (steps 4 and 6) |
| Rebuild, do not copy | `.venv/` (5.6 GB), the `ditalltracker` conda env (`~/.conda/envs/`), `__pycache__/`, `.pytest_cache/` | | Setup scripts (step 5) |

Any new untracked file that matches none of these patterns goes into the tarball, so nothing is dropped
silently; the pack script prints the five largest bundled files. Nothing is on Hugging Face yet (checked
2026-12-17).

| Public path | Size | Source | Restored by |
|---|---|---|---|
| `external/alltracker`, `tapnet`, `DiTracker`, `co-tracker` | 820 MB | GitHub, commits pinned in `configs/trackers.json` | `restore_untracked.sh` (the only local changes are build files and one stray character in a DiTracker comment) |
| `checkpoints/cogvideox-2b/` | 13 GB | [zai-org/CogVideoX-2b](https://huggingface.co/zai-org/CogVideoX-2b) | `download.py --what cogvideox` |
| `checkpoints/alltracker.pth`, `alltracker_kub.pth` | 126 MB | [aharley/alltracker](https://huggingface.co/aharley/alltracker) | `download.py --what weights` |
| `checkpoints/scaled_online.pth` | 97 MB | Pinned in `configs/trackers.json` | `python scripts/tracking.py setup-model` |
| `data/alltracker/kubric_au/` | 11 GB | [aharley/alltracker_data](https://huggingface.co/datasets/aharley/alltracker_data) | `download.py --what kubric24` |
| `data/tapvid_davis/` | 2.4 GB | DeepMind TAP-Vid | `download.py --what davis` |
| `data/robotap/` | 5.8 GB | DeepMind RoboTAP split0 | `python scripts/tracking.py download` |
| `models/DiTallTracker/demo_video/monkey.mp4` | 9 MB | Dropbox | `download_video.sh` |
| CoTracker3 Kubric, outside the repo at `/storage/ice-shared/cs8803dml/Deformable-Tracking/data/CoTracker3_Kubric/train` | 219 GB (160 GB of archives) | [facebook/CoTracker3_Kubric](https://huggingface.co/datasets/facebook/CoTracker3_Kubric) | Step 7 |

Hugging Face holds the only-copy files because it keeps a copy after the ICE account ends, and
uploads and downloads resume. A free account has 100 GB of private storage
([Hub storage limits](https://huggingface.co/docs/hub/storage-limits)). The third-party and team data go
by `rsync` instead, which the SkyNet wiki prefers to `scp`, so they are not re-hosted. `wget` alone
cannot pull from ICE, which serves no HTTP. It can fetch a single file from the private Hub repo
(`wget --header="Authorization: Bearer $HF_TOKEN" https://huggingface.co/datasets/<hf_user>/deformable-tracking-untracked/resolve/main/deformable_tracking_untracked.tar.gz`),
but `hf download` also resumes and checks hashes.

### 1. On PACE ICE: pack and upload

Wait until no job is writing to `results/` or `models/DiTallTracker/logs/`; the restore check reports
any file that changed during packing. Then, from the repo root (about 1 minute plus the upload):

```sh
source .venv/bin/activate            # has the `hf` CLI
hf auth login                        # needs a WRITE token; `hf auth whoami` to check
UPLOAD=1 bash migration/pack_untracked.sh    # writes ../deformable_tracking_migration/, uploads both repos
```

Re-run the same command to resume an interrupted upload or to pick up newer files. Then open both
repos on huggingface.co and check that they say **Private**.

### 2. On SkyNet: storage, GitHub key, clone, `hf` CLI

```sh
ssh <gt_user>@sky1.cc.gatech.edu
mkdir -p $SKY && ln -s $SKY ~/flash          # lab storage, linked from home as the wiki suggests
ssh-keygen -t ed25519 && cat ~/.ssh/id_ed25519.pub   # add it at github.com/settings/keys
cd $SKY
git clone git@github.com:thedannyliu/Deformable_Object_Tracking.git && cd Deformable_Object_Tracking
git checkout <your branch>
# Miniconda in lab storage, with caches kept out of home (add these lines to ~/.bashrc):
wget https://repo.anaconda.com/miniconda/Miniconda3-latest-Linux-x86_64.sh
bash Miniconda3-latest-Linux-x86_64.sh -b -p $SKY/miniconda3 && rm Miniconda3-latest-Linux-x86_64.sh
source $SKY/miniconda3/etc/profile.d/conda.sh
export HF_HOME=$SKY/.cache/huggingface PIP_CACHE_DIR=$SKY/.cache/pip
pip install -U huggingface_hub && hf auth login       # a READ token is enough here
```

### 3. On PACE ICE: rsync the large data

ICE nodes can reach `sky1` on port 22 (checked on 2026-12-17). There is no SSH key from ICE to SkyNet,
so `rsync` asks for your GT password; to avoid that, run `ssh-copy-id <gt_user>@sky1.cc.gatech.edu` once.
From the repo root on ICE:

```sh
rsync -ahr --info=progress2 --files-from=../deformable_tracking_migration/RSYNC_LIST.txt \
  . <gt_user>@sky1.cc.gatech.edu:$SKY/Deformable_Object_Tracking/    # write $SKY out in full
```

Re-run the command to resume. If ICE access is already gone, get DOT from Dataverse again, re-render the
VR-Folding clips with `vr_fair_rebuild.sbatch` (it checks them against the committed hashes), and re-run
the DOT benchmark for `results/dot_C01/data`.

To skip Hugging Face entirely, add `--files-from` lines for `checkpoints/ditalltracker`, and copy the
bundle as well: `rsync -ah ../deformable_tracking_migration/bundle <gt_user>@sky1.cc.gatech.edu:$SKY/`.
In step 4, then run `BUNDLE_DIR=$SKY/bundle SKIP_WEIGHTS=1 bash migration/restore_untracked.sh`.

### 4. On SkyNet: restore

The wiki asks for anything heavier than editing to run under Slurm, including untarring:

```sh
srun -p hays-lab -A hays-lab --qos=short -c 4 --mem=8G -t 2:00:00 bash migration/restore_untracked.sh
```

It clones the four `external/` repos at their pinned commits, downloads and unpacks the tarball,
checks every file against `MANIFEST.tsv`, downloads `checkpoints/ditalltracker/`, and lists any
rsync data still missing. It never overwrites an existing file, so re-run it after step 3 if needed.
If compute nodes have no internet, run it on `sky1` instead: it is network-bound and light.

### 5. Rebuild the environments

Both setup scripts are plain bash and do not need PACE modules. Run them on a compute node
(`srun ... --pty bash`), because head nodes are for light work only.

```sh
bash models/DiTallTracker/scripts/setup_env_pace_ice.sh    # `ditalltracker` env; ends with SETUP_DONE
conda create -y -n py310 python=3.10 && conda activate py310
bash scripts/setup_tracking.sh                              # .venv (needs python3.10 on PATH)
```

Both environments install `torch==2.6.0+cu124`, which needs a driver that `nvidia-smi` reports as
CUDA 12.x. The old SkyNet wiki says the cluster was on CUDA 11.2 drivers. Check a GPU node before
building; if it is still 11.x, the torch version has to change.

### 6. Re-download public weights and data

```sh
conda activate ditalltracker
python models/DiTallTracker/scripts/download.py --what weights cogvideox kubric24 davis   # ~27 GB
source .venv/bin/activate
python scripts/tracking.py setup-model      # checkpoints/scaled_online.pth (external/co-tracker is already cloned)
python scripts/tracking.py download         # data/robotap (5.8 GB)
(cd models/DiTallTracker/demo_video && bash download_video.sh)
```

### 7. CoTracker3 Kubric (219 GB, outside the repo)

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

### 8. Adapt the Slurm scripts

The `.sbatch` files and the `training_scripts/*.sh` files under `models/` use PACE ICE settings:
`--account=coc --qos=coc-ice`, `module load anaconda3`, and `--gres=gpu:l40s:N` GPU requests. On SkyNet,
replace these with your lab's account, partition and QoS, a GPU `--constraint`, and
`source $SKY/miniconda3/etc/profile.d/conda.sh`. Also export `COTRACKER_KUBRIC_ROOT` in the
scripts that train or evaluate on CoTracker3 Kubric.
