# DiTallTracker on the VR-Folding benchmark, comparable with the team runs

This folder holds what is needed to score DiTallTracker checkpoints on the same VR-Folding benchmark
as the six published systems ([2026-10-28-vr-fair100](../2026-10-28-vr-fair100/RESULTS.md)) and
the cloth-training runs, with numbers that can sit in the same table.

## What "comparable" rests on

Three things must be identical: the input clips, the scorer and the way per-clip scores are averaged.
All three were checked on PACE ICE on 2026-12-17.

| | Check | Result |
|---|---|---|
| Clips | The 192 evaluation clips (96 held-out garments, uniform and textured) that the cloth-training runs used, against the published `per_asset_metrics.csv` (GT and query SHA256) and the archived per-clip records (RGB, GT, query and metadata SHA256) | All 192 match |
| Scorer | archived predictions for all 11 team-table runs, rescored with [`vr_fair_report.score_arrays`](../../../tracking_benchmark/campaigns/vr_fair_report.py#L35) | Every per-clip AJ, δ avg and OA identical |
| Averaging | Each condition is an equal-category mean over assets ([`stratified`](../../../tracking_benchmark/campaigns/vr_fair_report.py#L82); clips without eligible samples skipped), and a table column is the mean of the uniform and textured means ([`summarize`](../../../tracking_benchmark/campaigns/vr_fair_score_extra.py#L56)) | All 4 columns of all 11 runs reproduce the team table to 0.01 |

`python -m tracking_benchmark.campaigns.vr_fair_team_runs` re-runs the last two checks from the
copied predictions, and exits with an error if any value differs.

## Files

| File | What |
|---|---|
| [`results_256px.md`](results_256px.md) | Results at 256 px for the released AllTracker, `quick_control`, `quick_dit` and `lora_8h` (2026-12-17) |
| `input_hashes.csv` | RGB, GT, query and metadata SHA256 of all 200 prepared clips (192 evaluation + 8 development). The published package records only GT and query hashes. The rebuild and the worker also enforce the RGB hash, because the model sees `rgb.npy` and a re-render with other library versions can change pixels while the GT still matches. The metadata hash is recorded only: `metadata.json` contains a machine path |
| `team_runs.json` | The 11 team runs: table label, training steps, source folder on PACE ICE, and the team-table values |
| `team_runs_per_clip.csv` | All six metrics for every clip of every team run, written by `vr_fair_team_runs.py`. `vr_fair_score_extra.py` reads it, so the comparison rows need no predictions |

Git-ignored data (in `data/vr_fair_20261028/`, copied from the project's
`/storage/ice-shared/cs8803dml/team-eliu354-mu-zero-tracking/data/vr_fair_20261028/`):

| Path | Size | What |
|---|---|---|
| `prepared/` | 1.6 GB | 200 clips: `rgb.npy` (256×256), `gt.npz`, `queries.json`, `metadata.json` |
| `quality/` | 62 KB | One preparation record per garment; `vr_fair_rebuild --enqueue-only` reads it |
| `team_runs/` | 36 MB | the project's per-clip predictions for the 11 team runs |

The TAP-Vid scorer is vendored in
[`tracking_benchmark/evaluation/third_party/tapnet/`](../../../tracking_benchmark/evaluation/third_party/tapnet/README.md)
(byte-identical to the pinned commit, with the same SHA256 check), so scoring needs no tapnet clone.

## The two evaluation settings

The benchmark clips are 256×256. Each DiTallTracker checkpoint is evaluated twice, as the model ids
`<key>_512` and `<key>_256` ([`EVAL_SETTINGS`](../../../tracking_benchmark/core/extra_models.py#L21)).
Both use 4 refinement iterations, the count DiTallTracker trains with (`train_kubric_frac.py`), and the
published visibility rule (visibility × confidence ≥ 0.6), so the two settings differ only in input resolution.

| Setting | Input | Why |
|---|---|---|
| `512` | 256×256 upsampled to 512×512 | DiTallTracker trains on 384×512 Kubric crops; this is also the published AllTracker row's input |
| `256` | Native 256×256, no resize | The input size of the project's WAN + AllTracker and native AllTracker runs (which use 3 iterations, their own training setting) |

**Upsampling scheme** ([`run_ditalltracker.track`](../../../tracking_benchmark/adapters/run_ditalltracker.py#L74)),
the same as the published AllTracker row ([`run_rgb_tracker.alltracker`](../../../tracking_benchmark/adapters/run_rgb_tracker.py#L48)):

1. Every frame is resized with `cv2.resize(..., interpolation=cv2.INTER_LINEAR)`, i.e. bilinear, to
   width 512 and height `round(H · 512 / W / 16) · 16` = 512
   ([lines 78-80](../../../tracking_benchmark/adapters/run_ditalltracker.py#L78-L80)). The height is a
   multiple of 16 because the DiT patchifies the 8×-downsampled VAE latents by 2.
2. Query points are mapped with [`resize_matrix`](../../../tracking_benchmark/core/geometry_bridge.py#L4), a
   pixel-centre scaling, x' = s·x + (s − 1)/2 with s = 2 ([line 79](../../../tracking_benchmark/adapters/run_ditalltracker.py#L79)).
3. The model predicts dense flow and visibility/confidence on the 512×512 grid. Inside it, CogVideoX Q/K
   features (32×32 tokens at 512 px) are bilinearly upsampled 2× to AllTracker's stride-8 grid
   ([`net.py` line 60](../../../models/DiTallTracker/ditalltracker/net.py#L60)).
4. Flow and visibility/confidence are sampled bilinearly at the exact resized query
   (`grid_sample`, `align_corners=True`), and tracks are mapped back to 256×256 with the inverse matrix
   ([lines 93-95](../../../tracking_benchmark/adapters/run_ditalltracker.py#L93-L95)).

At 256 px, steps 1 and 2 are identities. Every prediction's `run.json` records the setting, `input_resize`,
the internal size, `lora_source` and the peak GPU memory.

## Running it

From the repository root, with the `ditalltracker` env and `data/vr_fair_20261028/{prepared,quality}` in place:

```sh
cp configs/ditalltracker_models.example.json configs/ditalltracker_models.json   # one key per checkpoint
sbatch models/DiTallTracker/scripts/eval_vr_folding_512.sbatch quick_dit
sbatch models/DiTallTracker/scripts/eval_vr_folding_256.sbatch quick_dit
```

Each job runs [`eval_vr_folding.sh`](../../../models/DiTallTracker/scripts/eval_vr_folding.sh). The script:

1. Queues the 192 clips, after checking them against `input_hashes.csv` (`vr_fair_rebuild --enqueue-only`;
   no network needed).
2. Runs one adapter subprocess per clip (`vr_fair_worker`). Before each run, the worker checks the clip's
   RGB, GT, query and metadata hashes again.
3. Writes `results/vr_fair100_rebuild/extra_report/RESULTS.md`, `report.json` and `per_asset.csv`
   (`vr_fair_score_extra`).

Each checkpoint gets a block with its 512 px and 256 px rows, the 11 team runs and the six published
systems, all on the same assets. Columns are the team table's (mean AJ, large-motion PCK@4, reappearance
PCK@4, reappearance correct+visible@4), followed by uniform and textured AJ, δ avg and OA. A paired
mean-AJ difference with a 95% asset-bootstrap interval is given against every row. Jobs are resumable:
resubmit after a timeout. Without Slurm, run
`bash models/DiTallTracker/scripts/eval_vr_folding.sh <key> <512|256>` on a GPU machine.

GPU memory: at 256 px the longest clip (147 frames) peaked at 11.5 GiB on an RTX 6000. At 512 px, CogVideoX
attention ran out of memory on that 24 GB Turing card, which cannot use the memory-efficient attention
kernels, so the 512 px script requests an A40.

The `#SBATCH` partition, account and QoS lines are SkyNet's `hays-lab` settings; change them on other
clusters.

## On a new machine

Copy `data/vr_fair_20261028/` (1.6 GB) with the rest of the git-ignored files (see the [asset restore instructions](../../../migration/README.md)). To re-render the clips from the public dataset instead, use
`tracking_benchmark/campaigns/vr_fair_rebuild.sbatch`, which needs numpy 1.26 (`requirements-vr-prep.txt`).
Only clips whose RGB, GT and query hashes match `input_hashes.csv` are queued. Then check the clips and
the team rows with `python -m tracking_benchmark.campaigns.vr_fair_team_runs`.
