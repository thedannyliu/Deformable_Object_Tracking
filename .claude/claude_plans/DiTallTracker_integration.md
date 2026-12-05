# DiTallTracker

Plan for reproducing DiTracker with the AllTracker head instead of CoTracker3. Update the copied alltracker code at [models/DiTallTracker/](../../models/DiTallTracker/). Redownload or move any DiTracker components over so that all of the code for DiTallTracker lives in [models/DiTallTracker/](../../models/DiTallTracker/).
Environment and run commands: [models/DiTallTracker/README.md](../../models/DiTallTracker/README.md).

## Context

DiTracker ([project page](https://cvlab-kaist.github.io/DiTracker/),
[arXiv 2512.20606](https://arxiv.org/abs/2512.20606), [code](https://github.com/cvlab-kaist/DiTracker))
computes a matching cost from the attention query/key features of a frozen, LoRA-adapted
video diffusion transformer (CogVideoX-2B). It fuses that cost with a light ResNet cost and
refines tracks with the CoTracker3 head, trained on Kubric only.

DiTallTracker keeps the DiT cost but feeds it to the dense AllTracker head
([arXiv 2506.07310](https://arxiv.org/abs/2506.07310), [code](https://github.com/aharley/alltracker)).
The goal is a dense tracker that is more robust under deformation, occlusion and
corruption, evaluated on TAP-Vid-DAVIS and on this repo's deformable-object benchmark.

Decisions made so far:

- The head starts from the released `alltracker.pth`, rather than being trained from scratch on Kubric.
- Training targets L40S 48 GB GPUs, with A40 and A100 as drop-in alternatives. The Quadro RTX 6000 (Turing) has no native bf16, so it is not a target.
- Training runs at 384×512 (height × width), AllTracker's resolution for 24-frame Kubric. The 56-frame clips keep AllTracker's 256×384.
- Training uses 2 GPUs: one trains on 24-frame clips and the other on 56-frame clips, as AllTracker's script already does for 2 GPUs.

Pinned sources (`configs/trackers.json`): AllTracker `e755313`, DiTracker `54fe297`, both
in the git-ignored `external/`. Links below into `external/` resolve only after cloning.
DiTallTracker uses the AllTracker copy in `models/DiTallTracker/`. The clone in `external/alltracker`
stays unmodified, because the benchmark's AllTracker baseline runs from it.

## What the upstream code does

### DiTracker

- **Feature extractor:** `VDMEncoder` in
  [feature_extractor.py](../../external/DiTracker/cotracker/models/core/cotracker/feature_extractor.py#L12-L107).
  - Each frame is VAE-encoded on its own ([L53-L60](../../external/DiTracker/cotracker/models/core/cotracker/feature_extractor.py#L53-L60)).
  - The encoder runs the CogVideoX-2B transformer at timestep 19, with an empty-prompt T5
    embedding computed once at init ([L39-L50](../../external/DiTracker/cotracker/models/core/cotracker/feature_extractor.py#L39-L50)).
  - It returns the attention Q and K of layer 17, head 2. The head dim is 64 and the grid is
    H/16 × W/16 (VAE ×8, patch 2).
- **Modified diffusers:** the bundled fork stops the forward pass after the last hooked
  layer ([cogvideox_transformer_3d.py:L492](../../external/DiTracker/diffusers/src/diffusers/models/transformers/cogvideox_transformer_3d.py#L492)).
  Layers 18 and up are never run.
- **Chunking:** frames are processed in chunks of 13, with global frame 0 prepended to each
  chunk. The Q/K maps are then bilinearly upsampled to the head's stride
  ([ditracker.py:L113-L136](../../external/DiTracker/cotracker/models/core/cotracker/ditracker.py#L113-L136)).
- **Cost** ([ditracker.py:L204-L251](../../external/DiTracker/cotracker/models/core/cotracker/ditracker.py#L204-L251)):
  - Query-support-patch Q · target-window K / √d, with a softmax over the target window.
  - The ResNet cost is built the same way.
  - The two are concatenated (`resnet_fuse_mode="concat"`) before `corr_mlp`.
- **LoRA** ([train.py:L56-L102](../../external/DiTracker/train.py#L56-L102),
  [build_cotracker.py](../../external/DiTracker/cotracker/models/build_cotracker.py)):
  - r = 128, α = 64.
  - Blocks 0–16 adapt `to_q/to_k/to_v/to_out.0`; block 17 adapts `to_q/to_k` only.
  - Transformer in bf16 with gradient checkpointing.
- **Training:** AdamW at lr 5e-4, OneCycle schedule, 50k steps, Kubric MOVi-F, 480×720 crops.
- **Loss:** visible ×0.05 + invisible ×0.01 + visibility BCE + confidence
  ([train.py:L211-L245](../../external/DiTracker/train.py#L211-L245)). This is the same
  weighting AllTracker uses.

### AllTracker

- **Features:** `get_fmaps` builds stride-8 ConvNeXt features with C = 2·dim, split into
  flow and context halves ([alltracker.py:L179-L224](../../external/alltracker/nets/alltracker.py#L179-L224)).
- **Cost:** `forward_window` repeats the frame-0 anchor features over the window. It builds an
  all-pairs `CorrBlock` (5 levels, radius 4, 405 channels) and samples it around
  `coords1 + flow` each iteration ([alltracker.py:L490-L577](../../external/alltracker/nets/alltracker.py#L490-L577),
  [blocks.py:L81-L130](../../external/alltracker/nets/blocks.py#L81-L130)).
- **Where the cost enters the update block:** the first layer of `BasicMotionEncoder`,
  `convc1` ([blocks.py:L1093-L1114](../../external/alltracker/nets/blocks.py#L1093-L1114)).
- **Training:** [train_stage1.py](../../external/alltracker/train_stage1.py) uses Lightning Fabric.
  - `forward_batch_sparse` supervises the dense flow at sparse Kubric tracks
    ([L113-L282](../../external/alltracker/train_stage1.py#L113-L282)).
  - Data: `kubric_au` (24 frames, 384×512) and `ce64/kublong` (56 frames, 256×384).
- **Eval:** [test_dense_on_sparse.py](../../external/alltracker/test_dense_on_sparse.py) reads
  `<dataset_root>/tapvid_davis/tapvid_davis.pkl`, `<dataset_root>/robotap`, and so on.
- **Released weights** ([HF](https://huggingface.co/aharley/alltracker)): `alltracker.pth`
  (full mix) and `alltracker_kub.pth` (Kubric only). The Kubric-only checkpoint serves as the
  synthetic-only baseline.

### Compatibility notes

- DiTracker pins `pytorch_lightning==1.6.0`, but AllTracker needs 2.4.0 and `lightning_fabric`.
  We use only DiTracker's diffusers fork and `VDMEncoder`, so a single env with AllTracker's
  requirements works. DiTracker's package is installed with `--no-deps`.
- AllTracker imports its own top-level `datasets` package. Hugging Face `datasets` must not
  be installed in the same env.
- CogVideoX-2B uses fixed sin-cos positional embeddings, and the fork recomputes them for
  other sizes ([embeddings.py:L736-L755](../../external/DiTracker/diffusers/src/diffusers/models/embeddings.py#L736-L755)).
  So 384×512 inputs run, but the paper used 480×720. Feature quality at 384×512 is checked in P1.

## Design

New code lives in `models/DiTallTracker/ditalltracker/`. The clones in `external/` are not edited.

1. **`dit_features.py`**
   - Wraps `VDMEncoder` (imported from the editable `external/DiTracker` install).
   - Applies DiTracker's LoRA config.
   - Caches the empty-prompt T5 embedding to disk, so T5-XXL is not loaded on every run.
2. **`net.py`: `DiTAllTracker(nets.alltracker.Net)`**
   - `get_fmaps` override:
     - Runs the DiT in chunks of [frame 0 + up to 12 frames].
     - Upsamples Q and K (64 + 64 channels) from stride 16 to stride 8.
     - Concatenates them onto AllTracker's feature maps along the channel dim. The existing
       window slicing (`fmaps[:, 0]` as anchor, `fmaps[:, ara]` as targets) in `forward` and
       `forward_sliding` then carries them unchanged. Q must go only on the anchor frame and K only on the target frames.
   - `forward_window` override:
     - Splits the channels and runs the original path on the AllTracker channels.
     - Adds a `DiTCorrBlock`: anchor Q · target K / √64, a 5-level pyramid by area-pooling K,
       sampling of the (2r+1)² window at `coords1 + flow`, and a softmax over each level's
       window. This matches DiTracker's cost and adds 405 channels.
     - Converts both cost volumes to fp32 once, when they are built. Without this, training runs
       out of memory on an L40S (see [Memory and compute](#memory-and-compute)). Use a `CorrBlock`
       subclass that runs `self.corr_pyramid = [c.float() for c in self.corr_pyramid]` after
       `super().__init__()`. Overriding `corr` has no effect, because upstream calls
       `CorrBlock.corr` by class name.
     - There is no query support patch: in the dense setting, neighbouring query pixels play that role.
   - Fusion:
     - `motion_encoder.convc1` output += `convc1_dit(dit_corr)`, where `convc1_dit` is a new
       1×1 conv, zero-initialised.
     - This is concat fusion written as an additive branch. At step 0 the model reproduces
       `alltracker.pth` exactly.
3. **`train_ditalltracker.py`**: a copy of `train_stage1.py`; the original is not edited.
   - Loads `alltracker.pth` with `strict=False`, so only the new modules start untrained.
   - Wraps the DiT in LoRA and runs under bf16 autocast.
   - Learning rates: pretrained AllTracker parameters at 1e-5 (AllTracker's stage-2 rate);
     LoRA and `convc1_dit` at 1e-4.
   - Defaults to 50k steps, with 384×512 crops (256×384 for the 56-frame clips).
   - Reuses `forward_batch_sparse` and AllTracker's losses.
   - Reuses DiTracker checkpointing: AllTracker's save function writes the whole model, so our copy needs the same filtering as DiTracker. Without it, each checkpoint would be about 4.7 GB instead of 0.4 GB.
4. **`eval_ditalltracker.py`**: a copy of `test_dense_on_sparse.py` that loads DiTAllTracker
   plus its LoRA weights.
5. **Slurm scripts:** `train_quick.sbatch`, `train.sbatch`, `train_24f_1gpu.sbatch` and `eval.sbatch`.
   - `train_quick.sbatch` runs first, to check early whether the Q/K features help: 1 GPU, 24-frame Kubric
     clips at 384×512, 2,000 steps.
     - **Reuse DiTracker's released LoRA and freeze CogVideoX.** The weights in `external/DiTracker/checkpoint/`
       are already trained for point matching, so only the tracking head has to learn.
     - **Train an AllTracker-only control** for the same 2,000 steps, with the same seed. Fine-tuning on
       Kubric alone can shift the scores, so compare against the control as well as the original `alltracker.pth`.
     - **Set `--max_steps 2000`** so the learning-rate schedule finishes. Stopping a 50k run early would test
       the model at a high learning rate.
     - **Compare on DAVIS and corrupted DAVIS** (severity 2, as in the paper), where the Q/K features should help
       most. AllTracker's README says scores vary by about ±0.1 between runs.
     - **Time:** about 1.4 h for DiTallTracker (2.4 s per step) and 20 min for the control (0.6 s per step), measured
       on an L40S without data loading. Request 4 hours to run both in one job.
     - **Next step:** a clear win over the control justifies the longer runs below. A tie is inconclusive after
       so few steps, and a clear loss means checking for a bug first.
   - The default GPU is L40S. A40 or A100 are selected with
     `sbatch --gres=gpu:<type>:<n>` at submit time.
   - `train.sbatch` requests 2 GPUs on one node for 8 hours. The `coc-ice` QoS allows 960 GPU-minutes
     per job, so 8 hours is the longest a 2-GPU job can run.
   - 50k steps take roughly 57 hours at about 4.1 s per step (measured on one GPU with similar variants,
     not this exact design), so expect about 8 jobs. Each job resumes from the last checkpoint with
     `--init_dir`, `--load_optimizer`, `--load_scheduler` and `--load_step`.
   - Save every 500 steps instead of 2000, and leave the frozen CogVideoX weights out of the checkpoints.
   - `train_24f_1gpu.sbatch` is a separate experiment: 1 GPU, 24-frame Kubric clips only, at 384×512.
     - It runs the same `train_ditalltracker.py` under its own `--exp` name. With 1 GPU, the script
       already uses only the 24-frame clips.
     - It requests 16 hours, the longest a 1-GPU job can run. 50k steps take roughly 50 hours at about
       3.6 s per step (same caveat as above), so expect about 4 jobs.
     - It sees one clip per step instead of two, so differences from the 2-GPU run are not due to clip
       length alone.

## Memory and compute

Peak VRAM of one training step on an L40S (45 GiB usable), batch size 1, bf16, with LoRA and
AdamW. Measured with random weights and a stand-in loss, since memory depends on tensor shapes.
Values marked "est." add the measured DiT overhead to a measured AllTracker-only run.

| Variant                                                               | 24 frames, 384×512 | 56 frames, 256×384 |
| --------------------------------------------------------------------- | ------------------ | ------------------ |
| AllTracker alone                                                      | 32.4 GiB           | 33.0 GiB           |
| Q/K concatenated into AllTracker's cost, 1 head (64 channels)         | 37.8 GiB           | 38.8 GiB           |
| Q/K concatenated into AllTracker's cost, all 30 heads (1920 channels) | 38.7 GiB           | 40.2 GiB           |
| Separate Q/K volume, without the fp32 fix                             | out of memory      | out of memory      |
| **Separate Q/K volume, with the fp32 fix (this design)**              | **~37 GiB (est.)** | **~40 GiB (est.)** |

- **Most of the added cost is CogVideoX itself.** Its transformer and VAE weights take 4.1 GiB, and
  LoRA training keeps another 1.3 GiB (24 frames) for the backward pass. Any use of Q/K pays for
  the weights, including seeding the initial flow.
- **Compute (24 frames):** a forward pass goes from about 5 to 147 TFLOPs, of which the VAE is about
  82 and the DiT about 60. A training step with 1-head concatenation goes from 0.6 s to 3.6 s.
- **The fp32 fix:** under bf16 autocast, AllTracker's `grid_sample` converts the cost volume to fp32
  on every refinement iteration and keeps each copy for the backward pass. Converting once saved
  9.4 GiB with the separate volume (24 frames, AllTracker only), and the flow output was identical.
- **Why not concatenate into one volume:** it is cheap, but the result is the AllTracker cost plus
  the Q·K cost, so the two cannot be weighted or softmaxed separately.
- **Possible further saving:** about 1.7 GiB (calculated) by not loading DiT blocks 18–29 and the
  VAE decoder, which are never run.

## Phases

- **P0, done:** this plan, the README, and the env and download scripts
  (`models/DiTallTracker/scripts/`).
- **P1, smoke test on a GPU node:**
  - Load `alltracker.pth` and run its demo.
  - Run `VDMEncoder` on 13 frames at 384×512. Expected shapes: Q and K are [1, 13, 64, 24, 32].
- **P2:** `dit_features.py`, `net.py`, `train_ditalltracker.py`, `eval_ditalltracker.py`,
  `train_quick.sbatch`, `train.sbatch`, `train_24f_1gpu.sbatch` and `eval.sbatch`.
- **P3:** the quick run (`train_quick.sbatch`). If it looks promising, a debug run (`MAX_STEPS=200`), then the full 50k-step run, for both the 2-GPU and the 1-GPU experiment. Check the debug run's peak VRAM
  against the estimates in [Memory and compute](#memory-and-compute).
- **P4, evaluation:**
  - TAP-Vid-DAVIS and corrupted DAVIS (the ImageNet-C code in `external/DiTracker/robustness`).
  - Baselines: `alltracker.pth`, `alltracker_kub.pth`, and the released DiTracker (CoTracker3 head).
  - Then register the model in this repo's benchmark (`configs/trackers.json`,
    `tracking_benchmark/adapters/run_rgb_tracker.py`).

## Verification

- **P0:** `bash -n` on every script, and `sbatch --test-only` on every sbatch.
- **After the env build:**
  `PYTHONPATH=models/DiTallTracker python -c "import nets.alltracker, peft, diffusers; from cotracker.models.core.cotracker.feature_extractor import VDMEncoder"`.
- **P2:**
  - With zero-initialised `convc1_dit`, DiTAllTracker's output equals AllTracker's on the
    demo video (max |Δflow| ≈ 0).
  - Overfitting a handful of Kubric clips drives the loss down.
- **P4:** DAVIS AJ, δ_avg and OA from `eval_ditalltracker.py`, compared with the baselines on the same split.

## Risks

- **Memory and speed:** the full design should fit on an L40S with the fp32 fix, but only its parts
  have been measured. The 56-frame Kubric clips are the tightest case, at about 40 of 45 GiB. The
  fallback is to train on `kubric_au` only.
- **Resolution:** the DiT grid is effectively stride 16, which may limit fine localisation.
  The ResNet cost path is kept to recover detail.
- **Init RAM:** T5-XXL takes a lot of RAM at init, which is why the prompt embedding is cached.
- **Mismatch with the paper:** 384×512 instead of 480×720 may weaken the DiT features. Check
  in P1. Training at 480×720 is not a ready fallback: AllTracker alone ran out of memory there on an
  L40S (24 frames, without the fp32 fix). Retest with the fix before relying on it.
