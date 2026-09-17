# Inference-only 3D tracking audit

Status is based on completed artifacts, not submitted jobs. No tracker or world model was trained.

The clearest current signals are: T-shirt shape consistency deteriorates at low input FPS; reference-depth resampling materially compromises the LSFOdyssey geometry intervention; and DOT corner material error appears at the first update. These support targeted geometry/identity diagnostics, not a claim that one method solves deformable tracking.

## Existing six clips

Completed 12 frozen-track lifting runs (six clips × AllTracker/CoTracker3). All annotated visible positions have usable cached depth; maximum round-trip error is 0.0000208 source pixels. This validates conversion, not 3D accuracy. The original 2D scores are unchanged. Cached VGGT geometry has unverified metric scale.

See `six_clip_lifting.csv` and `six_clip_lifting.json` for per-clip results and input hashes.

## Official TrackDeform3D samples

The first 300 source frames are used. Input FPS labels use the official driver's nominal 30 FPS and strides 1/2/3/6; the downloaded RGB-D arrays contain no capture timestamps. Raw predictions are scored. Upstream videos show offline Gaussian-smoothed tracks. Supplied depth/masks and optional EE association are privileged relative to RGB-only input. Core timing excludes loading, mask production, rendering and evaluation.

| Object | Mode | Input FPS | Repeat | Core FPS | p95 update ms | Valid metric frames | Edge RMSE mm | Chamfer mm |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| cloth | observation | 30 | 0 | 1.00 | 1022.8 | 299/299 | 1.8929008156061236 | 4.662940672964702 |
| cloth | official | 10 | 0 | 0.91 | 1242.7 | 99/99 | 3.1445841895036977 | 4.917720544214965 |
| cloth | official | 15 | 0 | 0.83 | 1244.1 | 149/149 | 2.905296311323616 | 4.87752350558745 |
| cloth | official | 30 | 0 | 0.98 | 1033.7 | 299/299 | 1.8929008156061236 | 4.662940672964702 |
| cloth | official | 30 | 1 | 0.99 | 1027.5 | 299/299 | 1.8929008156061236 | 4.662940672964702 |
| cloth | official | 30 | 2 | 0.91 | 1206.9 | 299/299 | 1.8929008156061236 | 4.662940672964702 |
| cloth | official | 5 | 0 | 0.94 | 1074.9 | 49/49 | 7.687890401880282 | 6.024016544971561 |
| dlo | official | 30 | 0 | 30.90 | 34.6 | 299/299 | 1.2727541430051916 | 4.668782160808511 |
| fabric | observation | 30 | 0 | 1.80 | 598.3 | 299/299 | 2.337811994614456 | 7.281371418689062 |
| fabric | official | 10 | 0 | 1.87 | 581.3 | 99/99 | 2.259183538458058 | 7.350527699775731 |
| fabric | official | 15 | 0 | 1.87 | 582.8 | 149/149 | 2.2482350312128383 | 7.351637559107228 |
| fabric | official | 30 | 0 | 1.87 | 584.5 | 299/299 | 2.2307393346080504 | 7.332305363681572 |
| fabric | official | 30 | 1 | 1.89 | 581.7 | 299/299 | 2.2307393346080504 | 7.332305363681572 |
| fabric | official | 30 | 2 | 1.88 | 582.7 | 299/299 | 2.2307393346080504 | 7.332305363681572 |
| fabric | official | 5 | 0 | 1.84 | 581.3 | 49/49 | 2.298868495775865 | 7.382780598111871 |

**These are shape-consistency metrics against the input geometry, not independent material-point tracking accuracy.** Repeat runs on each object use the same requested CPU host; cross-object speed differences include point count/topology and host differences.

Frequency comparisons must use the common-timestamp table; full-run means above sample different timestamps at different FPS.

Upstream Chamfer evaluation samples clouds/surfaces; different frame strides can change random samples. Small Chamfer differences should not be interpreted as deterministic accuracy gains.

EE audit: T-shirt official and no-EE raw trajectories are exactly identical in this sample. The released `ClothTrackerFull._track` fixes four re-detected geometric corners directly rather than consulting the initialized EE mapping. Consequently, this is not evidence that an active EE constraint has no benefit. Fabric trajectories do change when EE input is removed.

Matched timestamps (49 post-initialization source frames per run):

| Object | Input FPS | Edge RMSE mm | Chamfer mm |
|---|---:|---:|---:|
| cloth | 30 | 1.947 | 4.665 |
| cloth | 15 | 2.942 | 4.818 |
| cloth | 10 | 3.205 | 4.809 |
| cloth | 5 | 7.688 | 6.024 |
| fabric | 30 | 2.243 | 7.347 |
| fabric | 15 | 2.264 | 7.347 |
| fabric | 10 | 2.264 | 7.361 |
| fabric | 5 | 2.299 | 7.383 |

## LSFOdyssey depth intervention

Completed sequences: 20/20. All groups use reference cameras; estimated depth receives one first-frame-only reference scale. Scores are descriptive development-pilot results. 3D errors use dataset units.

| Method | Videos | 2D delta avg | Mean 3D EPE | Mean of per-video 3D medians | Finite 3D fraction |
|---|---:|---:|---:|---:|---:|
| tapip3d_estimated | 20 | 0.8607 | 4.89392 | 4.73705 | 1.0000 |
| tapip3d_reference | 20 | 0.7795 | 5.59150 | 3.28489 | 1.0000 |
| alltracker_estimated | 20 | 0.8763 | 4.91887 | 4.71517 | 0.9992 |
| alltracker_reference | 20 | 0.8763 | 7.41548 | 4.37554 | 0.9992 |
| gt2d_estimated | 20 | 1.0000 | 4.88779 | 4.70788 | 1.0000 |
| gt2d_reference | 20 | 1.0000 | 6.09037 | 3.68861 | 1.0000 |

Reference-depth quality: supplied depth and trajectory depth disagree at some visible GT points. Bilinear resizing can mix foreground and distant background. Full results remain primary; per-sequence JSON also reports a 5% native-and-working depth consistency stratum. That stratum was introduced after inspecting the first pilot and is exploratory. It must not be presented as a pre-registered clean-test score.

| Depth sampling diagnostic | Videos | Within 5% of trajectory depth |
|---|---:|---:|
| 512_bilinear_bilinear_query | 20 | 60.4% |
| 512_nearest_exact_bilinear_query | 20 | 75.4% |
| native_bilinear | 20 | 84.5% |
| native_nearest | 20 | 94.4% |

Equal weight per video. This establishes that resampling contributes substantially to the reference condition; current results do not isolate correspondence under perfect geometry. Native nearest sampling also has disagreement, so resolution alone is not a complete explanation.

Paired source-group diagnostics (left minus right; positive 2D delta is better):

| Subset | Comparison | Source groups | 2D delta difference | Exploratory bootstrap 95% interval |
|---|---|---:|---:|---|
| results | tapip3d_reference − tapip3d_estimated | 8 | -0.0458 | [-0.0983, -0.0012] |
| results | alltracker_reference − tapip3d_reference | 8 | 0.0652 | [0.0238, 0.1141] |
| results | alltracker_estimated − tapip3d_estimated | 8 | 0.0193 | [0.0053, 0.0350] |
| reference_consistent_results | tapip3d_reference − tapip3d_estimated | 8 | -0.0335 | [-0.0865, 0.0134] |
| reference_consistent_results | alltracker_reference − tapip3d_reference | 8 | 0.0533 | [0.0137, 0.1024] |
| reference_consistent_results | alltracker_estimated − tapip3d_estimated | 8 | 0.0199 | [0.0052, 0.0370] |

Adjacent clips and camera variants are grouped by source name before resampling. Few source groups, development-set selection and post hoc stratification limit inference; these intervals are not confirmatory significance tests. Raw paired 3D statistics are in `lsfodyssey_paired_diagnostics.json`.

## Sensor-sample neural baselines

Completed object/frame-rate settings: 0/8. All methods share the finite first-frame official graph nodes (fabric 36; T-shirt 57). TAPIP3D receives their initial 3D positions; RGB trackers receive their projections. Future depth holes remain invalid. TrackDeform3D also receives masks/topology and EE association.

| Object | Input FPS | Method | Finite nodes | Edge RMSE mm | Point-to-input-cloud mm |
|---|---:|---|---:|---:|---:|

Point-to-input-cloud distance is not symmetric Chamfer and is not independent material accuracy. GPU timings are single inference calls including their first update, not repeated warmed measurements; model loading and rendering are excluded from recorded core forward time. Hardware differs from CPU graph tracking.

GT-2D lifting is an evaluator-only diagnostic. Missing predictions remain failures in PCK; EPE is conditional on finite predictions and is accompanied by coverage. Occluded TAPIP3D errors are stored separately.

## DOT C01 material-coordinate diagnostic

Completed first 120 frames, 36 graph nodes, observation-only TrackDeform3D. Mean 3D error: 1.611; median: 0.787; P90: 6.643, in released **PLY mesh units**. Mean 2D error: 0.887 pixels at 256-normalized resolution. Finite output fraction: 100.0%.

Depth and masks are rasterized from the released UV-derived mesh. Material reference uses fixed first-frame triangle IDs and barycentric weights; future predictions are never reassigned to their nearest surface point. This is one privileged-geometry diagnostic, not a real RGB-D sensor benchmark or a method ranking.

Release inconsistency: C01 correspondence TXT 3D coordinates are exactly half the PLY mesh coordinates. The fixed ×2 conversion was checked on every selected frame; the tracker and evaluation both use PLY units. The metric scale remains unverified. Calibration reprojection P99 is 1.34 source pixels. Other scenes require separate calibration/scale checks.

Material errors by graph role (descriptive, same single sequence):

| Role | Nodes | Mean EPE (PLY units) |
|---|---:|---:|
| corners | 4 | 7.651 |
| boundary_without_corners | 16 | 0.973 |
| interior | 16 | 0.739 |

Corner nodes have larger errors starting at the first update in this diagnostic. This motivates checking an initialization-to-tracking definition mismatch and whether re-detected geometric corners preserve material identity; it is not yet evidence of a general long-horizon drift mechanism. See `results/3d_audit/dot/C01/material_error_roles.png`.

## Interpretation limits

- The original six scenes are development evidence, not a matched material-effect experiment.
- Sample shape agreement cannot prove material identity.
- LSFOdyssey tests geometry sensitivity outside a dedicated cloth setting.
- No forecasting improvement or training-supervision causal claim is supported by this inference-only batch.

## Artifacts

- English execution history: `../../EXPERIMENT_LOG.md`.
- Raw predictions, logs, overlays, and interactive views: `../../../results/3d_audit/`.
- Official upstream source and input hashes: `trackdeform_downloads.json`, per-run `audit.json`, and `six_clip_lifting.json`.
