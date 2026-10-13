# Public-GT material tracking results

Measured results for custom frame-zero query subsets. DOT is reconstructed mesh reference/geometric self-visibility; VR is a new cloth-only fixed-camera render; material-ray-v2 supersedes the original pixel-proxy reference when present; RoboTAP is released human-assisted2D tracks. Dataset scores are separate. No ranking against official full benchmarks.

## Completion and timing

- smoke_v2: {'completed': 12, 'cached': 0, 'failed': 0, 'running': 0, 'data_unavailable': 0}.
- scale: {'completed': 288, 'cached': 0, 'failed': 0, 'running': 0, 'data_unavailable': 0}.
- controls: {'completed': 188, 'cached': 0, 'failed': 0, 'running': 0, 'data_unavailable': 0}.
- vr_ray_v2: {'completed': 40, 'cached': 0, 'failed': 0, 'running': 0, 'data_unavailable': 0}.
- vr_ray_v2_controls: {'completed': 36, 'cached': 0, 'failed': 0, 'running': 0, 'data_unavailable': 0}.

Times are child-process end-to-end (imports/model loading, preprocessing/inference, saving/checksums); overlays excluded. Native synchronized core time is available for AllTracker/CoTracker3; native settings/temporal access differ. GPU inference is serialized. CPU acquisition/rendering may overlap host timing. Cold-start first TAPNext++/Track-On2 processes are separated from warm forecasts.

## Held-out group macro PCK@4

| Dataset | Model | Groups | PCK4 mean / 95% bootstrap CI | Correct+visible4 | Large-displacement PCK4 |
|---|---|---:|---|---|---|
| DOT | alltracker | 20 | 100.0% [100.0%, 100.0%] (n=20) | 100.0% [100.0%, 100.0%] (n=20) | 100.0% (n=1; CI not estimable) |
| DOT | cotracker3_online | 20 | 100.0% [100.0%, 100.0%] (n=20) | 100.0% [100.0%, 100.0%] (n=20) | 100.0% (n=1; CI not estimable) |
| DOT | tapnextpp | 20 | 100.0% [100.0%, 100.0%] (n=20) | 100.0% [99.9%, 100.0%] (n=20) | 100.0% (n=1; CI not estimable) |
| DOT | trackon2 | 20 | 99.7% [99.6%, 99.8%] (n=20) | 99.5% [99.4%, 99.6%] (n=20) | 100.0% (n=1; CI not estimable) |
| RoboTAP | alltracker | 29 | 94.0% [90.0%, 97.4%] (n=29) | 93.0% [88.1%, 97.0%] (n=29) | 86.2% [80.5%, 91.3%] (n=20) |
| RoboTAP | cotracker3_online | 29 | 92.9% [88.5%, 96.7%] (n=29) | 91.2% [85.7%, 95.9%] (n=29) | 81.6% [73.6%, 89.2%] (n=20) |
| RoboTAP | tapnextpp | 29 | 86.9% [79.1%, 93.1%] (n=29) | 86.1% [78.5%, 92.6%] (n=29) | 55.8% [42.1%, 68.9%] (n=20) |
| RoboTAP | trackon2 | 29 | 88.2% [82.9%, 92.7%] (n=29) | 86.2% [79.6%, 91.8%] (n=29) | 75.6% [66.7%, 84.5%] (n=20) |
| VR-Folding-rendered-material-ray-v2 | alltracker | 8 | 64.3% [59.4%, 68.4%] (n=8) | 56.3% [51.7%, 60.6%] (n=8) | 1.7% [0.7%, 3.0%] (n=8) |
| VR-Folding-rendered-material-ray-v2 | cotracker3_online | 8 | 65.5% [60.0%, 70.5%] (n=8) | 63.8% [57.7%, 69.4%] (n=8) | 0.5% [0.0%, 1.2%] (n=8) |
| VR-Folding-rendered-material-ray-v2 | tapnextpp | 8 | 65.5% [60.8%, 69.7%] (n=8) | 55.2% [51.3%, 59.0%] (n=8) | 4.5% [1.5%, 7.3%] (n=8) |
| VR-Folding-rendered-material-ray-v2 | trackon2 | 8 | 64.2% [61.5%, 66.9%] (n=8) | 51.9% [46.4%, 57.2%] (n=8) | 5.3% [1.4%, 10.6%] (n=8) |

Groups are motion/trial units; garment independence is unknown for DOT and objects can recur across Robo trials. VR uses distinct garment IDs. Confidence intervals are descriptive source bootstrap, not proof of general significance; no frame/point pseudo-replication. All tests are relative to source-reference validity.

DOT stationary PCK4 is98.8% across20held-out groups; high overall PCK does not validate large-motion recovery. Corrected full VR stationary macro is60.1%. See [task-coverage analysis](../../../reference/PUBLIC_GT_RESEARCH_INSIGHTS_zh_TW.md).

## Initialization perturbation

Exact vs prescribed x-offset8 normalized pixels retains ORIGINAL material-point GT. Queries in exact condition are generated from same-frame GT. This demonstrates initialization sensitivity and failures despite correct inputs, but cannot determine whether the original six human queries were wrong.

| Dataset | Model | Paired groups | Exact minus offset PCK4 / CI |
|---|---|---:|---|
| DOT | cotracker3_online | 20 | 100.0% [100.0%, 100.0%] (n=20) |
| DOT | tapnextpp | 20 | 100.0% [100.0%, 100.0%] (n=20) |
| RoboTAP | cotracker3_online | 29 | 91.5% [86.6%, 95.8%] (n=29) |
| RoboTAP | tapnextpp | 29 | 85.2% [77.4%, 91.8%] (n=29) |
| VR-Folding-rendered-material-ray-v2 | cotracker3_online | 8 | 64.8% [59.2%, 69.9%] (n=8) |
| VR-Folding-rendered-material-ray-v2 | tapnextpp | 8 | 63.3% [58.3%, 67.9%] (n=8) |

Paired primary-effect JSON additionally contains the predeclared maximum12-comparison family-adjusted99.583% bootstrap bounds (10000resamples). Descriptive95% intervals alone are not a familywise significance claim. Oracle reappearance and motion controls are separated.

[oracle_pairs.json](oracle_pairs.json) — separately privileged diagnosis; not deployable-method score.

[ensemble_candidate_ceiling.json](ensemble_candidate_ceiling.json) — separately privileged diagnosis; not deployable-method score.

## Re-detection and visual review

Official AJ_RD from pinned TAPNext++ code is evaluated only on fully known visibility/finite GT point timelines. Unknown bands are never mapped hidden. Eligible-event durations and source denominators accompany scores; no-events means unavailable, not zero. Exported-frame units differ from capture FPS.

[Local overlay review](../../../results/public_gt_20261013/primary_review/review.html). GTgreen, predictionmagenta (hollow=predictedhidden), ambiguous GTyellow. Full source IDs/queries/hashes in local quality_manifest and versioned source manifest. User exports public_gt_qualitative_review.json; save under results/public_gt_20261013/. Qualitative notes do not silently change GT.

DINOv3 exact ViT-S+ access is now authorized; backbone revision and hashes are pinned,6public development GPU smokes passed. Six-clip replay completed12runs; public source-matched expansion144runs and scoring432comparison rows are completed; overlays are generating. The independent CNN verifier completed72clips with scores and overlays: [verifier results](VERIFIER_RESULTS.md). Full held-out scores are sealed in [DINOv3 scored results](DINOV3_SCORED_RESULTS_zh_TW.md); scoring completion is separate from overlay completion. See the [consolidated measured summary](../../../reference/RESEARCH_RESULTS_zh_TW.md) for update time, completed tables and exact denominators.

Evidence: [source metrics](per_source_metrics.csv), [results](results.json), [run provenance](run_provenance.json), [protocol](PROTOCOL.md).
