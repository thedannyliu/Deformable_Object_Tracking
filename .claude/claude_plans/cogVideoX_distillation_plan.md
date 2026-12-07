# Distilling CogVideoX-2B features for 16 GB GPUs

Plan for replacing the CogVideoX-2B feature extractor in DiTracker / DiTallTracker with a distilled student that
runs, and can be trained, within **15.5 GB** of GPU memory. Code: [models/cogVideoXDistillation/](../../models/cogVideoXDistillation/)
([README](../../models/cogVideoXDistillation/README.md)).
Related plans: [DiTallTracker_integration.md](DiTallTracker_integration.md),
[exp2_complete_feat_map_replacement.md](exp2_complete_feat_map_replacement.md).

*Everything in this plan was written by Claude.*

## Summary

- **What is distilled:** DiTracker's matching features, the layer-17, head-2 query and key maps (Q, K: 64 channels at
  stride 16) of LoRA-adapted CogVideoX-2B. They are distilled together with the **match distributions** they induce
  (softmax of Q·K over each frame), since this softmax is what DiTracker's cost and DiTallTracker's `DiTCorrBlock` use.
- **Finding 1: memory alone does not require distillation.** Inference of the teacher already fits. Run lean (blocks
  0–17 only, LoRA merged, fp16, no VAE decoder, no T5), it peaks at **~5 GiB** on a 16 GB V100. With the full
  DiTallTracker forward pass on top, it peaks at **~7–8 GiB**. The budget is broken by *training* (DiTallTracker LoRA
  training peaks at 35.6 GiB on an L40S), and the cost that matters at inference is **compute**: ~142 TFLOPs per 24 frames,
  more than half of it in the VAE encoder.
- **Usable now: the lean teacher.** DiTallTracker's own `DiTFeatures` runs out of memory under the cap (14.1 GiB).
  The lean teacher in [teacher.py](../../models/cogVideoXDistillation/cogvideox_distill/teacher.py) fits, and with
  `quick_dit`'s head it gives exactly `quick_dit`'s DAVIS score (AJ 63.3). So DiTallTracker *inference* on 16 GB cards
  needs no distillation.
- **Finding 2: both students already train within the budget.** A training step of either student fits on the V100
  (measured in real `distill.py` runs: TinyCog 12.7 GiB, FastQK 9.0 GiB). So the whole pipeline (cache, distil, evaluate) runs on 16 GB cards.
- **Two students**, both drop-in replacements for `DiTFeatures` (same input and output):
  1. **TinyCog**, recommended first: CogVideoX-2B pruned in depth. The VAE is replaced by a 2M-parameter CNN stem, and 6 of
     blocks 0–16 are kept, initialised from the teacher (as TinyFusion does). Only the Q/K projections of block 17 are
     kept. 347M parameters, **~7× fewer FLOPs** than the teacher.
  2. **FastQK**: AllTracker's own ConvNeXt plus a 4-block space-time transformer, 20M parameters, **~58× fewer
     FLOPs**. Higher risk: it does not inherit the video prior, and has to learn it from the teacher's outputs.
- **Training without retraining the tracker:** students are trained on features only, from a cache of teacher
  outputs. They are then dropped into a DiTallTracker head that was trained with the teacher, unchanged. This is
  MobileSAM's "decoupled distillation". Fine-tuning the head comes only after this.
- **Gate before investing much:** in DiTallTracker's `quick_dit` run, the CogVideoX features were tied with the
  AllTracker-only control on DAVIS (see [Context](#context)). The first phase therefore checks that the *teacher*
  helps somewhere (`lora_8h`, the zero-shot probe, corrupted DAVIS) before long distillation runs.

## Context

### The 15.5 GB budget

- It is read as **15.5 × 10⁹ bytes = 14.44 GiB**, the stricter reading. Physical "16 GB" cards (V100-16GB, T4,
  RTX 4060 Ti 16GB, A4000, RTX 4080) have 16 GiB, and the CUDA context and other processes need headroom.
- It counts **everything the process holds on the GPU**: the CUDA context (0.30 GiB measured) plus PyTorch's *reserved*
  memory, not just allocated tensors. See `MemoryMeter` in [common.py](../../models/cogVideoXDistillation/cogvideox_distill/common.py).
- Every script calls `cap_memory()`, which caps PyTorch at the budget minus the context. A configuration that would not
  fit a 16 GB card fails with out-of-memory **on any GPU**, including the 48 GB L40S.
- **bf16 is not available on V100 or T4** (pre-Ampere). Everything runs in fp16 there, which is also what CogVideoX-2B
  was trained in and what its model card recommends
  ([CogVideoX-2b model card](https://huggingface.co/zai-org/CogVideoX-2b)). `amp_dtype()` picks bf16 on Ampere or newer
  and fp16 otherwise. Training in fp16 uses a GradScaler.

### What the teacher computes

As in [dit_features.py](../../models/DiTallTracker/ditalltracker/dit_features.py) and DiTracker
([arXiv 2512.20606](https://arxiv.org/abs/2512.20606), [code](https://github.com/cvlab-kaist/DiTracker)):

1. Each frame (in [0, 1]) is VAE-encoded on its own. 384×512 gives 16 × 48 × 64 latents.
2. Frames are run in chunks of 13: global frame 0, then 12 frames
   ([net.py:57-59](../../models/DiTallTracker/ditalltracker/net.py#L57-L59)).
3. Blocks 0–17 run with full 3D attention over 226 empty-prompt text tokens plus 13 × 24 × 32 video tokens, at
   timestep 19, with DiTracker's LoRA.
4. Q and K of block 17, head 2, after the per-head LayerNorm, become [T, 64, 24, 32] each.

DiffTrack ([arXiv 2506.17220](https://arxiv.org/abs/2506.17220), NeurIPS 2025) found that query-key similarity in only
some layers carries temporal matching. DiTracker builds on that by picking one layer and head, so a student only has to
reproduce **one 64-d head**, which makes this an unusually narrow, and so promising, distillation target.

### Results so far that bear on this plan

From `models/DiTallTracker/logs/ditall_quick_7568462.out` (DAVIS, 384×512, severity-2 corruptions):

| Model                          | clean AJ | gaussian_noise AJ | defocus_blur AJ | jpeg AJ |
| ------------------------------ | -------- | ----------------- | --------------- | ------- |
| `alltracker.pth`               | 63.3     | 46.2              | 60.9            | 59.2    |
| `quick_control` (2k steps)     | 63.3     | 45.5              | 60.8            | 59.4    |
| `quick_dit` (2k steps, frozen released LoRA) | 63.3 | 46.2       | 60.9            | 59.6    |

`quick_dit` beats the control by 0.1–0.7 AJ under corruption, which is within the ±0.1–0.5 run-to-run noise. The
`lora_8h` run (new LoRA, 5,925 steps) has finished training, but its evaluation is not in the logs yet. **Distilling only
pays off if the teacher pays off.** Phase 0 checks that.

## Measurements (16 GB V100, fp16)

Measured with [profile_memory.py](../../models/cogVideoXDistillation/cogvideox_distill/profile_memory.py), in this
session, on random inputs: memory depends only on shapes. "On device" = CUDA context + PyTorch peak reserved. Budget
14.44 GiB. The students were untrained, which changes nothing here.

| Workload (384×512) | Teacher | TinyCog | FastQK |
| ------------------ | ------- | ------- | ------ |
| Q/K for 24 frames (2 chunks) | 3.6 s; 5.1 GiB | 0.59 s; 3.4 GiB | 0.13 s; 1.0 GiB |
| DiTallTracker inference, 24 frames, 4 iterations | 7.5 s (first call, no warm-up); 7.0 GiB | 2.2 s; 5.6 GiB | 1.1 s; 4.0 GiB |
| DiTallTracker inference, 104 frames (longest DAVIS video) | 19.8 s; 8.0 GiB | 6.7 s; 7.2 GiB | 4.6 s; 5.7 GiB |
| One distillation training step, 1 × 13 frames, AdamW, grad. checkpointing (random targets) | — (not trained) | 1.56 s; 9.8 GiB | 0.30 s; 10.6 GiB |
| `distill.py` on cached Kubric chunks, all losses (feature, match, GT, latent) | — | 1.65 s; **12.7 GiB** | 0.31 s; 9.0 GiB |
| Trainable parameters | (1.1 B frozen) | 347 M | 20 M |

Everything fits, with 4–5 GiB to spare in the worst case. **DiTallTracker's current `DiTFeatures` does not fit**: with the cap in place, it ran out of memory at 14.1 GiB encoding one 13-frame chunk, because its VAE runs in fp32 on all 13 frames at once. The lean teacher encodes 4 frames at a time in fp16 ([teacher.py](../../models/cogVideoXDistillation/cogvideox_distill/teacher.py)). So even before any distillation, the lean teacher is what makes DiTallTracker inference possible on a 16 GB card. The tracker rows use an untrained AllTracker head; its memory
depends on shapes alone. The first teacher run, in a separate test, took 3.6 s for 24 frames: 1.0 s per chunk in the VAE
and 0.8 s in the transformer. So the VAE is the larger part of the time, and it is what the stem removes.

FLOPs per 24 frames at 384×512, from `torch.utils.flop_counter` for the students and the DiTallTracker plan for the teacher:

| Extractor | Parameters run | FLOPs (24 frames) | vs teacher |
| --------- | -------------- | ----------------- | ---------- |
| Teacher: VAE encoder + blocks 0–17 | ~1.1 B | ~142 T (VAE ~82, DiT ~60) | 1× |
| TinyCog: stem + 6 blocks + Q/K head | 347 M | ~21 T (stem 0.6, blocks ~20) | ~7× fewer |
| FastQK: ConvNeXt + 4 blocks | 20 M | 2.4 T | ~58× fewer |

### Smoke test (V100, this session)

Every script was run end to end on a 16 GB V100 under the cap:

- **The lean teacher matches DiTallTracker's `DiTFeatures`** on a real Kubric clip: Q cosine 0.9997, K cosine 0.9999,
  match KL 0.001, argmax agreement 99.9%.
- **The decoupled route works without retraining:** DiTallTracker with the lean teacher swapped in and `quick_dit`'s head
  unchanged scores **AJ 63.3, δ_avg 76.6, OA 89.6** on clean DAVIS. That is exactly `quick_dit`'s score with
  `DiTFeatures`, at 6.7 GiB peak allocated. So `eval_tracker.py` is a faithful harness for students.
- **Caching:** 6 Kubric clips gave 12 chunks at 4.8 MB each, ~4 s per clip, 4.9 GiB peak.
- **Training:** 20 steps each of the stem stage (0.11 s/step, 6.1 GiB), TinyCog stage B (1.65 s/step, 12.7 GiB) and
  FastQK (0.31 s/step, 9.0 GiB). These runs only check the pipeline, not quality.
- **Zero-shot probe, teacher, first 3 DAVIS videos:** δ_avg 48.4 clean and 45.4 with Gaussian noise, at 154 ms/frame and
  5.2 GiB. The 20-step FastQK scores 2.5, i.e. untrained, at 7 ms/frame and 1.4 GiB.

Verified: with all 17 blocks kept and the teacher's own latents in place of the stem, TinyCog reproduces the teacher.
Q cosine is 0.99999, match KL 0.0002, and argmax agreement 98.5% (fp16 rounding on near-ties). The pruned path
(`QKHead`, the fixed timestep embedding, the block loop) is therefore exact, and any gap after pruning comes from the
pruning itself.

## Methods considered

| Method | Source | Used here? |
| ------ | ------ | ---------- |
| **Depth pruning + distillation**: drop most blocks, initialise the student from teacher layers, distil to recover | TinyFusion, CVPR 2025 ([arXiv 2412.01199](https://arxiv.org/abs/2412.01199)): learned layer masks; a pruned DiT-XL at <7% of pre-training cost and 2× speed | **Yes: TinyCog.** Uniform block choice first; TinyFusion's learned choice is a later ablation |
| **Decoupled distillation**: distil the encoder alone, then reuse or fine-tune the original decoder | MobileSAM ([arXiv 2306.14289](https://arxiv.org/abs/2306.14289)): SAM's ViT-H encoder distilled to a tiny ViT on one GPU in under a day, with the mask decoder kept | **Yes**: students train on features only; DiTallTracker's head is reused |
| **Pair-wise (relational) distillation**: match similarities between positions, not only per-pixel features | Structured KD for dense prediction ([arXiv 1903.04197](https://arxiv.org/abs/1903.04197)) | **Yes**: the match-distribution KL, which is the quantity tracking uses |
| **Distilling diffusion features for correspondence** | DistillDIFT, WACV 2025 ([code](https://github.com/CompVis/distilldift)): fuses two foundation models into one smaller model for semantic correspondence; CleanDIFT, CVPR 2025 ([arXiv 2412.03439](https://arxiv.org/abs/2412.03439)): noise-free diffusion features without a timestep | Supports the approach. CleanDIFT's point already holds here: DiTracker uses clean latents at t = 19 |
| **Tiny VAE**: a small pretrained encoder for CogVideoX latents | TAEHV ([github.com/madebyollin/taehv](https://github.com/madebyollin/taehv)) ships `taecvx` weights for CogVideoX; lower quality than the full VAE, [0, 1] inputs, no latent scaling | **Alternative to our stem.** It compresses time 4×, while DiTracker encodes each frame alone, so whether it encodes single frames well has to be checked |
| **Multi-teacher (agglomerative) distillation** | AM-RADIO, CVPR 2024 ([arXiv 2312.06709](https://arxiv.org/abs/2312.06709)); Theia, CoRL 2024 ([arXiv 2407.20179](https://arxiv.org/abs/2407.20179)) | **Later**: one student, with separate heads for CogVideoX Q/K and for DINOv2 |
| **Image foundation backbones for tracking** | DINOv2 for tracking: Track-On ([arXiv 2501.18487](https://arxiv.org/abs/2501.18487)), DINO-Tracker ([arXiv 2403.14548](https://arxiv.org/abs/2403.14548)), the zero-shot probing study ([arXiv 2408.13575](https://arxiv.org/abs/2408.13575)), in which Stable Diffusion features tracked best and DINOv2 next | FastQK uses AllTracker's ConvNeXt, which is local, already trained for tracking, and needs no download. DINOv2-S is an ablation |
| **Precision / quantisation** (fp16, int8, fp8) | CogVideoX-2b model card | Baseline only: it cuts memory, not FLOPs. fp16 is already the default here |

## Students

Both map images B,T,3,H,W in [0, 1] to [Q, K], each B,T,64,H/16,W/16, like the teacher. Code:
[students.py](../../models/cogVideoXDistillation/cogvideox_distill/students.py).

### TinyCog: CogVideoX-2B pruned in depth

- **Stem in place of the VAE encoder** ([Stem](../../models/cogVideoXDistillation/cogvideox_distill/students.py#L30)).
  Three stride-2 convolutions with residual blocks, 2.0M parameters and 0.6 TFLOPs per 24 frames, against the VAE's
  ~82. It is trained first (stage A) to output the teacher's scaled VAE latents, so the teacher's patch embedding and
  blocks receive inputs they already know.
- **Kept blocks:** 6 of blocks 0–16, by default 0, 3, 6, 9, 12 and 15, each with the LoRA merged and initialised from
  the teacher. TinyFusion found that the choice of layers matters most for how well the model recovers *after*
  fine-tuning, so [Phase 3](#phases) compares short runs of a few block sets.
- **Q/K head** ([QKHead](../../models/cogVideoXDistillation/cogvideox_distill/students.py#L45)): in block 17, Q and K are
  per-token functions of the block's input (AdaLN, then `to_q`/`to_k`, then the per-head LayerNorm). So the head keeps
  only those, with `to_q`/`to_k` cut to head 2's 64 rows. Block 17's attention, its FFN and the text-token path are not run.
- **Fixed timestep:** the timestep is always 19, so its embedding is a constant buffer, and the timestep MLP is dropped.
- Text tokens: the 226 empty-prompt tokens stay. They are 2% of the sequence, and the kept blocks were trained with them.

### FastQK: ConvNeXt plus a small space-time transformer

- AllTracker's ConvNeXt (from `alltracker.pth`, 12.7M parameters, stride 8, 384 channels), then a 2×2 stride-2 conv to
  stride 16, width 384.
- 4 pre-norm transformer blocks (6 heads, MLP ×4) with full attention over the 13 × 24 × 32 tokens, plus sin-cos
  embeddings for t, y and x. These blocks supply the temporal context that makes the DiT's features robust under
  occlusion and corruption.
- `to_q`/`to_k` (384 → 64) with the teacher's per-head LayerNorm. 20M parameters in all.
- The ConvNeXt trains at 0.1× the learning rate.

### Not chosen (for now)

- **Width pruning** (fewer heads or a narrower FFN in TinyCog's blocks): it adds work, and depth pruning is the bigger
  lever. It is the next step if TinyCog recovers well.
- **A stride-8 student:** the teacher's grid is stride 16, and DiTallTracker upsamples it bilinearly. A student could
  output stride-8 Q/K directly, but there is no stride-8 teacher signal, so this would need the ground-truth loss. It is
  worth trying after the first results.

## Losses

[losses.py](../../models/cogVideoXDistillation/cogvideox_distill/losses.py), built from
[metrics.py](../../models/cogVideoXDistillation/cogvideox_distill/metrics.py):

- **Feature loss** (weight 1): (1 − cosine) + smooth-L1, on Q and on K, per token.
- **Match-distribution loss** (weight 1), the main term: 512 anchor tokens per step, half in frame 0 (the
  tracker's anchor frame). For each anchor, its Q is dotted with every K of every frame, scaled by 1/√64,
  and passed through a softmax per frame. The loss is KL(teacher ‖ student). It costs about 20 MB.
- **Ground-truth matching** (weight 0.1, Kubric only): cross-entropy that frame 0's Q at each track matches K at the
  track's true token in later visible frames. This anchors the student to real correspondence, so it can improve on
  the teacher, not only copy it.
- **Latent anchor** (TinyCog stage B, weight 0.1): MSE from the stem to the teacher's latents, so the stem does not
  drift while the blocks adapt.
- **Student-only augmentation**, with p = 0.5 at severity 1–3: shot noise, Gaussian blur, contrast, pixelate, colour jitter.
  The student sees a degraded clip, and its target is the teacher's features **of the clean clip**. These are
  deliberately not the four corruptions that DAVIS-C scores (Gaussian noise, defocus blur, brightness, JPEG), so the
  robustness evaluation stays held out.

## Data

- **Teacher cache** ([cache_teacher.py](../../models/cogVideoXDistillation/cogvideox_distill/cache_teacher.py)): one
  file per 13-frame chunk. Each holds 13 JPEG frames, which the teacher itself ran on, so both models see the same
  pixels; Q and K in fp16; the VAE latents; and, for Kubric, the ground-truth tracks. That is about 4.8 MB per chunk (measured).
  - Training then never loads the teacher, which keeps training memory low and steps fast.
  - The cost is fixed crops: augmentation is photometric only, and on the student's input only.
- **Kubric** (`kubric_au`: 5,737 24-frame clips, i.e. 11,474 chunks, ~55 GB at the measured 4.8 MB per chunk; caching takes ~4 s per clip on a V100): on hand, and it has tracks for the
  ground-truth loss.
- **Real video: needed, and not chosen yet.** CogVideoX's value is its real-video prior, and a student that only ever
  sees Kubric may not inherit it. The data needs no labels. Candidates:
  - DAVIS-2017 train/unlabelled. Not the 30 TAP-Vid-DAVIS evaluation videos.
  - YouTube-VOS train.
  - The training split of this repo's deformable-object data, which targets the project's own domain.

  Put the videos in `data/real_videos` and submit [cache_real.sh](../../models/cogVideoXDistillation/training/training_scripts/cache_real.sh).
- **LoRA:** the cache is made with the released DiTracker LoRA, matching `quick_dit`'s head. If `lora_8h` turns
  out better, re-cache with `--lora checkpoints/ditalltracker/lora_8h` and pair the result with that run's head.

## Evaluation

All metrics live in [metrics.py](../../models/cogVideoXDistillation/cogvideox_distill/metrics.py). The TAP-Vid ones are
AllTracker's `compute_tapvid_metrics`, re-exported, so the scores match `eval_ditalltracker.py`.

1. **Fidelity** (validation split, every 1,000 steps): cosine of Q and K, match KL, and argmax agreement (the student's
   best match within 1 token of the teacher's).
2. **Zero-shot probe** ([probe_davis.py](../../models/cogVideoXDistillation/cogvideox_distill/probe_davis.py)):
   tracks DAVIS points by Q·K matching alone (argmax plus a 3×3 soft-argmax), on clean video and the 4 corruptions.
   It reports δ_avg, ms per frame and peak memory. This measures what the features themselves carry, with no tracker head
   to compensate, and is a cheap stand-in for the DiffTrack-style zero-shot evaluation.
3. **In the tracker** ([eval_tracker.py](../../models/cogVideoXDistillation/cogvideox_distill/eval_tracker.py)):
   DiTallTracker with the student in place of CogVideoX, using `quick_dit`'s head unchanged. It reports AJ, δ_avg and OA,
   clean and corrupted, through `eval_ditalltracker.evaluate`. A student counts as successful if it stays within ~0.5 AJ
   of the teacher here.
4. **Cost:** peak memory on device and time, from `profile_memory.py` on a V100, which is the 16 GB reference card.

## Phases

- **P0, done (this session):** this plan; the code in `models/cogVideoXDistillation/`; the V100 measurements; the
  TinyCog equivalence check; and the end-to-end smoke test ([Smoke test](#smoke-test-v100-this-session)).
- **P1, gate: is the teacher worth distilling?** (~1 day)
  - Evaluate `lora_8h` with `models/DiTallTracker/scripts/eval.sbatch` (not done yet).
  - Run the probe for the teacher (`eval.sbatch teacher`), its `lora_8h` variant
    (`teacher:checkpoints/ditalltracker/lora_8h`) and the model with no LoRA (`teacher:none`). For scale, the probing
    study reports DINOv2 nearest-neighbour matching at about 38 δ_avg^x on DAVIS
    ([arXiv 2408.13575](https://arxiv.org/abs/2408.13575)), under its own protocol.
  - Continue only if the teacher clearly helps somewhere, most likely under corruption. If it does not, distillation is
    still useful for speed, but the effort should go to DiTallTracker first.
- **P2, cache** (~6 GPU-hours over 4 shards): `cache_kubric.sh`. Choose the real-video source and run `cache_real.sh`.
- **P3, TinyCog:**
  - Stage A, the stem: `distill_tinycog_stem.sh`, 10k steps.
  - Stage B: `distill_tinycog.sh`, 20k steps, ~1.6 s per step on a V100, so ~9 h. A 16 h job covers it on a V100; an
    L40S should be faster.
  - Block-set ablation: 2k-step runs with `--keep` set to uniform (0 3 6 9 12 15), early (0–5), and late-heavy
    (0 2 8 12 14 16). Compare their validation fidelity.
- **P4, FastQK:** `distill_fastqk.sh`, 20k steps (~0.3 s per step on a V100).
- **P5, evaluation:** `eval.sbatch teacher <tinycog.pt> <fastqk.pt>` and `profile.sbatch <students>`. Fill in a results
  table here.
- **P6, close the gap**, if a student is within reach but short:
  - Fine-tune the DiTallTracker head on the student's features, with `train_timed.py` and the student as `model.dit`.
    This needs a small hook in DiTallTracker's `build_model`.
  - Train TinyCog with an online teacher and hidden-state matching per block, as TinyFusion does. The teacher plus
    TinyCog's training step is ~5 + 10 GiB, which is tight against 14.4. Use an L40S under the cap, or store teacher hidden states.
  - Learned block selection (TinyFusion), and width pruning.
- **P7, extensions:** a stride-8 student; a DINOv2 head (multi-teacher, as in AM-RADIO and Theia); swapping in
  `taecvx` for the stem; registering the best student in the deformable-object benchmark.

## Code map

All under [models/cogVideoXDistillation/cogvideox_distill/](../../models/cogVideoXDistillation/cogvideox_distill/):

| File | Contents |
| ---- | -------- |
| [common.py](../../models/cogVideoXDistillation/cogvideox_distill/common.py) | Budget constant, `cap_memory`, `MemoryMeter`, `amp_dtype`, DiTracker chunking (`chunked_qk`) |
| [teacher.py](../../models/cogVideoXDistillation/cogvideox_distill/teacher.py) | Lean teacher; `lora_state` reads the released LoRA or any DiTallTracker run |
| [students.py](../../models/cogVideoXDistillation/cogvideox_distill/students.py) | `Stem`, `QKHead`, `TinyCog`, `FastQK`, save/load |
| [losses.py](../../models/cogVideoXDistillation/cogvideox_distill/losses.py), [metrics.py](../../models/cogVideoXDistillation/cogvideox_distill/metrics.py) | Training loss; every metric |
| [data.py](../../models/cogVideoXDistillation/cogvideox_distill/data.py) | Cached-chunk dataset, video readers, student-only augmentations |
| [cache_teacher.py](../../models/cogVideoXDistillation/cogvideox_distill/cache_teacher.py), [distill.py](../../models/cogVideoXDistillation/cogvideox_distill/distill.py) | Cache, train |
| [probe_davis.py](../../models/cogVideoXDistillation/cogvideox_distill/probe_davis.py), [eval_tracker.py](../../models/cogVideoXDistillation/cogvideox_distill/eval_tracker.py), [profile_memory.py](../../models/cogVideoXDistillation/cogvideox_distill/profile_memory.py) | Evaluate, measure |
| [extractors.py](../../models/cogVideoXDistillation/cogvideox_distill/extractors.py) | `load_extractor("teacher" / "teacher:<lora>" / student.pt)`; `FeatureAllTracker` = DiTallTracker with any extractor |

Slurm scripts: [training/training_scripts/](../../models/cogVideoXDistillation/training/training_scripts/) (cache and
distil) and [scripts/](../../models/cogVideoXDistillation/scripts/) (`eval.sbatch`, `profile.sbatch`).

## Risks and open questions

- **The teacher may not help DiTallTracker.** See P1. The probe and corrupted DAVIS are the most likely places to show a
  benefit.
- **Kubric-only distillation may lose the real-video prior.** A real-video cache is the fix, and its source is still
  open (see [Data](#data)).
- **Robustness may not transfer.** DiTracker's main claim is robustness to corruption. Student-only augmentation with
  clean-clip targets is meant to carry it over, and DAVIS-C with held-out corruptions measures whether it does.
- **The stride-16 grid** limits fine localisation for any student that copies the teacher. The tracker head and
  AllTracker's own stride-8 cost compensate in DiTallTracker.
- **Long videos:** the tracker's memory grows with video length. The table above includes the 104-frame case, DAVIS's
  longest.
- **Storage:** ~55 GB for the Kubric cache, plus about 4.8 MB per real-video chunk.
