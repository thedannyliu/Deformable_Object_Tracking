# VR-Folding: six-model, paired-appearance evaluation

Frozen 2026-10-28 before new inference. User prioritizes one or two meaningful tables over completing a large campaign. No training.

## Scope and selected systems

RGB-only point tracking on new deterministic cloth-only renders of released synthetic folding motions. This is a custom VR-Folding rendered subset, not the original point-cloud benchmark, a real-world experiment, or a 3D-accuracy evaluation. No hands, external occluders, oracle resets, repeated-frame updates, GT depth or future GT enters tracker inference.

Six pinned released systems: CoTracker3 online, AllTracker, TAPNext++, Track-On-R, BootsTAPIR, TAPTRv3 R18. CoTracker3/AllTracker have native window lookahead; TAPNext++/Track-On-R/TAPTRv3 use native causal paths; BootsTAPIR is full-video offline. TAPTRv3 streaming global matching is TODO upstream. Native internal resolutions, support points, precision and reference attention backends remain recorded rather than being silently changed to force equality. This is a system comparison, not equal-compute or memory-mechanism causality. Results must name temporal access.

## Sources, split, appearance and queries

- Pin official HF revision `2d49d4ca4c9f7c6d8f97daedbeea99ccbb024878` and cached ZIP central directory SHA256 `448ab39df2236a89c3abda3ab7894ad5cc41f5b2d91ead79b5b995845120a43d`.
- Target24new asset-motions:6/category across Tshirt/Trousers/Top/Skirt. First reference-valid source per category is development; next5 are evaluation. All previously extracted asset IDs are excluded; one motion per asset, deterministic seeded hash ordering. Select from motion groups with at least32exported frames. Preserve every rejection and reason; no model-score selection. Two reserves/category allow reference failures.
- If full preparation or development-only timing cannot fit the bounded run, a balanced16asset fallback (1development+3evaluation/category) may be frozen BEFORE any evaluation inference. No outcome-based stopping or significance-based sample extension.
- Use every available export of each selected motion, original source-frame IDs and gaps recorded; do not interpolate mesh motion or invent capture FPS. One camera chosen from first-frame bounds only and held fixed.
- Common external RGB256x256, fixed first-frame camera/lighting; two paired conditions: uniform and procedural material-fixed texture (amplitude64,seed0), independent of query IDs. Same geometry, reference, timeline,16queries and pixel convention. Two conditions do not double independent sample count.
- Select16spatially spread unique material vertices using ONLY first-frame geometry/visibility. Deduplicate canonical+initial-position equivalents before selection; validate selected equivalence across exported poses only as reference QC, never refine query coordinates using future poses. No future-motion or reappearance selection.
- Continuous ray/triangle self-visibility, nonincident coplanar ties unknown. Preserve point IDs, source mapping and thin-shell material definitions. Thin-shell material identity does not certify surface-side identity.

This is a fresh split within this project; official test-split membership/pretraining exclusion is not certified. Whole-garment canonical/initial geometry hashes are recorded to detect exact source duplicates. Cached metadata exposed3887motion groups, versus3896folding videos in the paper; report manifest-based actual coverage with both inventory scopes explained rather than claiming complete official coverage.

## Engineering gates and resource bound

Run development sources first on all six models. Require strict checkpoint loads and actual model operation audits retained from existing adapters, common query/ID/shape validation, finite output checks and absence of gross initial coordinate errors. Development-only timing sets a conservative ETA and any balanced fallback before evaluation queue opens. New preparation/inference failures remain immutable attempts; retain them in coverage accounting. A submitted Slurm job is not a result.

One exclusive process per allocated GPU; six workers may execute models concurrently. Different GPU hardware is recorded; throughput is descriptive rather than a controlled hardware ranking. Process end-to-end timing includes imports/load/preprocessing/inference/save; exclude scoring/overlays and report separately. Initial worker budget3h20min; newly submitted Slurm jobs were subsequently bounded to2h30min and broadened to compatible CUDA12/13 NVIDIA GPUs to improve admission. Existing H200 worker retains its bounded3h20min budget. No unbounded queue or new training.

## Primary outputs: two compact tables

1. **Appearance and overall tracking:** six systems, uniform/textured delta-average (mean of PCK@1/2/4/8/16), paired texture-minus-uniform effect and descriptive95%CI. PCK@4, AJ, missing rate and exact denominators accompany the machine-readable report. Include stationary-coordinate control.
2. **Hard-case reliability:** large-displacement PCK@4 and reappearance position/correct+visible@4 for each appearance, plus source/event coverage. GT-visible predictions are evaluated even when predicted hidden; missing coordinates fail. No-event conditions are N/A, not zero. Report visibility separately from localization.

Large displacement: >=16normalized pixels from original query. Reappearance: >=3consecutive known-hidden exports followed by >=5consecutive known-visible exports; first5known-visible samples form the fixed post-event window. Out-of-frame transitions separately excluded from self-occlusion event counts where identifiable. Unknown samples break events. Delay, if supplied, is exported-observation delay with source gaps, not real-time recovery latency. Continuous errors are finite-position diagnostics with missing rate, never used to discard failed predictions.

Aggregate within asset first, then equal weight within category and equal weight across four categories. Bootstrap paired ASSETS within categories, seed0,2000resamples. Points/frames/conditions are not independent trials. Comparative effects are exploratory; do not claim significance from unadjusted intervals or choose models/checkpoints using evaluation outcomes. If event support is small, display denominators and uncertainty, not an unsupported recovery ranking.

## Evidence and provenance

Working campaign: `results/vr_fair_20261028/`; prepared sources: `data/vr_fair_20261028/`. Store frozen candidate/config/split manifests, downloaded member CRC/SHA, source/query/GT/RGB/checkpoint/adapter hashes, actual commands/exit codes, Slurm IDs, GPU/host/software, exclusions, attempt logs, and completion status. Versioned tables/results summarize completed common cohorts only; partial cohorts clearly labeled. Original historical artifacts remain unchanged.
