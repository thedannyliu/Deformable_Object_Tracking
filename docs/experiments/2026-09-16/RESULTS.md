# Inference-only 3D tracking audit

Status is based on completed artifacts, not submitted jobs. No tracker or world model was trained.

## Existing six clips

Completed 12 frozen-track lifting runs (six clips × AllTracker/CoTracker3). All annotated visible positions have usable cached depth; maximum round-trip error is 0.0000208 source pixels. This validates conversion, not 3D accuracy. The original 2D scores are unchanged. Cached VGGT geometry has unverified metric scale.

See `six_clip_lifting.csv` and `six_clip_lifting.json` for per-clip results and input hashes.

## Official TrackDeform3D samples

The first 300 source frames are used. Raw predictions are scored. Upstream videos show offline Gaussian-smoothed tracks. Supplied depth/masks and optional EE association are privileged relative to RGB-only input. Core timing excludes loading, mask production, rendering and evaluation.

| Object | Mode | Input FPS | Repeat | Core FPS | p95 update ms | Valid metric frames | Edge RMSE mm | Chamfer mm |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| cloth | official | 30 | 0 | 0.98 | 1033.7 | 299/299 | 1.8929008156061236 | 4.662940672964702 |
| cloth | official | 30 | 1 | 0.99 | 1027.5 | 299/299 | 1.8929008156061236 | 4.662940672964702 |
| dlo | official | 30 | 0 | 30.90 | 34.6 | 299/299 | 1.2727541430051916 | 4.668782160808511 |
| fabric | observation | 30 | 0 | 1.80 | 598.3 | 299/299 | 2.337811994614456 | 7.281371418689062 |
| fabric | official | 30 | 0 | 1.87 | 584.5 | 299/299 | 2.2307393346080504 | 7.332305363681572 |
| fabric | official | 30 | 1 | 1.89 | 581.7 | 299/299 | 2.2307393346080504 | 7.332305363681572 |
| fabric | official | 30 | 2 | 1.88 | 582.7 | 299/299 | 2.2307393346080504 | 7.332305363681572 |

**These are shape-consistency metrics against the input geometry, not independent material-point tracking accuracy.** Repeat runs on each object use the same requested CPU host; cross-object speed differences include point count/topology and host differences.

Frequency comparisons must use the common-timestamp table; full-run means above sample different timestamps at different FPS.

## LSFOdyssey depth intervention

Completed sequences: 2/20. All groups use reference cameras; estimated depth receives one first-frame-only reference scale. Scores are descriptive development-pilot results. 3D errors use dataset units.

| Method | Videos | 2D delta avg | Mean 3D EPE | Mean of per-video 3D medians | Finite 3D fraction |
|---|---:|---:|---:|---:|---:|
| tapip3d_estimated | 2 | 0.7361 | 0.44860 | 0.08557 | 1.0000 |
| tapip3d_reference | 2 | 0.6992 | 1.13468 | 0.05602 | 1.0000 |
| alltracker_estimated | 2 | 0.7661 | 0.46516 | 0.07928 | 0.9989 |
| alltracker_reference | 2 | 0.7661 | 4.36373 | 0.05034 | 0.9989 |
| gt2d_estimated | 2 | 1.0000 | 0.27386 | 0.05689 | 1.0000 |
| gt2d_reference | 2 | 1.0000 | 0.89386 | 0.01642 | 1.0000 |

Reference-depth quality: supplied depth and trajectory depth disagree at some visible GT points. Bilinear resizing can mix foreground and distant background. Full results remain primary; per-sequence JSON also reports a 5% native-and-working depth consistency stratum. That stratum was introduced after inspecting the first pilot and is exploratory. It must not be presented as a pre-registered clean-test score.

GT-2D lifting is an evaluator-only diagnostic. Missing predictions remain failures in PCK; EPE is conditional on finite predictions and is accompanied by coverage. Occluded TAPIP3D errors are stored separately.

## DOT C01 material-coordinate diagnostic

Completed first 120 frames, 36 graph nodes, observation-only TrackDeform3D. Mean 3D error: 1.611; median: 0.787; P90: 6.643, in released **PLY mesh units**. Mean 2D error: 0.887 pixels at 256-normalized resolution. Finite output fraction: 100.0%.

Depth and masks are rasterized from the released UV-derived mesh. Material reference uses fixed first-frame triangle IDs and barycentric weights; future predictions are never reassigned to their nearest surface point. This is one privileged-geometry diagnostic, not a real RGB-D sensor benchmark or a method ranking.

Release inconsistency: C01 correspondence TXT 3D coordinates are exactly half the PLY mesh coordinates. The fixed ×2 conversion was checked on every selected frame; the tracker and evaluation both use PLY units. The metric scale remains unverified. Calibration reprojection P99 is 1.34 source pixels. Other scenes require separate calibration/scale checks.

## Interpretation limits

- The original six scenes are development evidence, not a matched material-effect experiment.
- Sample shape agreement cannot prove material identity.
- LSFOdyssey tests geometry sensitivity outside a dedicated cloth setting.
- No forecasting improvement or training-supervision causal claim is supported by this inference-only batch.

## Artifacts

- English execution history: `../../EXPERIMENT_LOG.md`.
- Raw predictions, logs, overlays, and interactive views: `../../../results/3d_audit/`.
- Official upstream source and input hashes: `trackdeform_downloads.json`, per-run `audit.json`, and `six_clip_lifting.json`.
