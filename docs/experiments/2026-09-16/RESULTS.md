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

Completed object/frame-rate settings: 8/8. All methods share the finite first-frame official graph nodes (fabric 36; T-shirt 57). TAPIP3D receives their initial 3D positions; RGB trackers receive their projections. Future depth holes remain invalid. TrackDeform3D also receives masks/topology and EE association.

| Object | Input FPS | Method | Finite nodes | Edge RMSE mm | Point-to-input-cloud mm |
|---|---:|---|---:|---:|---:|
| cloth | 10 | trackdeform_official | 100.0% | 3.145 | 3.409 |
| cloth | 10 | alltracker_lifted | 84.4% | 82.193 | 20.739 |
| cloth | 10 | alltracker_native_depth_lifted | 85.8% | 18.940 | 3.374 |
| cloth | 10 | cotracker3_online_lifted | 81.8% | 105.245 | 29.157 |
| cloth | 10 | cotracker3_online_native_depth_lifted | 83.0% | 15.785 | 3.041 |
| cloth | 10 | tapip3d | 100.0% | 1.930 | 5.561 |
| cloth | 15 | trackdeform_official | 100.0% | 2.905 | 3.425 |
| cloth | 15 | alltracker_lifted | 84.9% | 87.527 | 22.047 |
| cloth | 15 | alltracker_native_depth_lifted | 86.3% | 21.124 | 3.684 |
| cloth | 15 | cotracker3_online_lifted | 82.2% | 110.615 | 28.717 |
| cloth | 15 | cotracker3_online_native_depth_lifted | 83.2% | 19.895 | 3.060 |
| cloth | 15 | tapip3d | 100.0% | 1.972 | 5.390 |
| cloth | 30 | trackdeform_official | 100.0% | 1.893 | 3.213 |
| cloth | 30 | alltracker_lifted | 84.8% | 100.442 | 24.289 |
| cloth | 30 | alltracker_native_depth_lifted | 86.0% | 34.680 | 5.479 |
| cloth | 30 | cotracker3_online_lifted | 81.5% | 103.636 | 27.548 |
| cloth | 30 | cotracker3_online_native_depth_lifted | 82.9% | 21.594 | 3.222 |
| cloth | 30 | tapip3d | 100.0% | 2.046 | 5.324 |
| cloth | 5 | trackdeform_official | 100.0% | 7.688 | 4.099 |
| cloth | 5 | alltracker_lifted | 85.3% | 81.623 | 21.087 |
| cloth | 5 | alltracker_native_depth_lifted | 86.1% | 16.712 | 3.090 |
| cloth | 5 | cotracker3_online_lifted | 83.6% | 94.517 | 27.214 |
| cloth | 5 | cotracker3_online_native_depth_lifted | 85.1% | 12.591 | 3.102 |
| cloth | 5 | tapip3d | 100.0% | 2.126 | 5.771 |
| fabric | 10 | trackdeform_official | 100.0% | 2.259 | 4.010 |
| fabric | 10 | alltracker_lifted | 96.5% | 29.429 | 7.971 |
| fabric | 10 | alltracker_native_depth_lifted | 96.6% | 15.862 | 3.847 |
| fabric | 10 | cotracker3_online_lifted | 97.9% | 20.808 | 7.234 |
| fabric | 10 | cotracker3_online_native_depth_lifted | 98.3% | 8.976 | 3.990 |
| fabric | 10 | tapip3d | 100.0% | 3.365 | 5.849 |
| fabric | 15 | trackdeform_official | 100.0% | 2.248 | 4.001 |
| fabric | 15 | alltracker_lifted | 96.6% | 31.454 | 8.534 |
| fabric | 15 | alltracker_native_depth_lifted | 96.4% | 15.584 | 3.861 |
| fabric | 15 | cotracker3_online_lifted | 97.2% | 24.032 | 7.657 |
| fabric | 15 | cotracker3_online_native_depth_lifted | 96.9% | 9.650 | 3.966 |
| fabric | 15 | tapip3d | 100.0% | 3.197 | 5.789 |
| fabric | 30 | trackdeform_official | 100.0% | 2.231 | 4.005 |
| fabric | 30 | alltracker_lifted | 96.4% | 30.622 | 8.284 |
| fabric | 30 | alltracker_native_depth_lifted | 96.3% | 13.722 | 3.881 |
| fabric | 30 | cotracker3_online_lifted | 96.7% | 24.666 | 7.764 |
| fabric | 30 | cotracker3_online_native_depth_lifted | 96.5% | 10.354 | 4.005 |
| fabric | 30 | tapip3d | 100.0% | 3.338 | 5.880 |
| fabric | 5 | trackdeform_official | 100.0% | 2.299 | 4.013 |
| fabric | 5 | alltracker_lifted | 97.6% | 32.571 | 8.324 |
| fabric | 5 | alltracker_native_depth_lifted | 97.3% | 15.507 | 3.898 |
| fabric | 5 | cotracker3_online_lifted | 97.8% | 13.729 | 5.594 |
| fabric | 5 | cotracker3_online_native_depth_lifted | 98.0% | 9.048 | 3.890 |
| fabric | 5 | tapip3d | 100.0% | 3.283 | 5.821 |

Point-to-input-cloud distance is not symmetric Chamfer and is not independent material accuracy. TrackDeform3D explicitly optimizes graph length and surface agreement, so these metrics favor its design. It uses native depth; TAPIP3D and plain lifting use 512×288 depth. Additional native-depth lifting retains the same 2D predictions and diagnoses resampling without model inference. This extra diagnostic was added after the first fabric result. GPU timings are single inference calls including their first update, not repeated warmed measurements; model loading, depth lifting and rendering are excluded from recorded core forward time. Hardware differs from CPU graph tracking.

Sensor baselines at common source timestamps (use this table for frequency comparisons):

| Object | FPS | Method | Timestamps | Finite nodes | Edge RMSE mm | Point-to-cloud mm |
|---|---:|---|---:|---:|---:|---:|
| fabric | 10 | trackdeform_official | 49 | 100.0% | 2.264 | 3.927 |
| fabric | 10 | alltracker_lifted | 49 | 96.7% | 30.605 | 8.549 |
| fabric | 10 | alltracker_native_depth_lifted | 49 | 96.4% | 15.902 | 3.834 |
| fabric | 10 | cotracker3_online_lifted | 49 | 97.9% | 14.935 | 6.070 |
| fabric | 10 | cotracker3_online_native_depth_lifted | 49 | 98.1% | 8.916 | 4.002 |
| fabric | 10 | tapip3d | 49 | 100.0% | 3.362 | 5.862 |
| fabric | 15 | trackdeform_official | 49 | 100.0% | 2.264 | 4.033 |
| fabric | 15 | alltracker_lifted | 49 | 96.8% | 36.869 | 9.676 |
| fabric | 15 | alltracker_native_depth_lifted | 49 | 96.3% | 15.711 | 3.947 |
| fabric | 15 | cotracker3_online_lifted | 49 | 97.1% | 18.416 | 6.666 |
| fabric | 15 | cotracker3_online_native_depth_lifted | 49 | 96.9% | 9.653 | 4.004 |
| fabric | 15 | tapip3d | 49 | 100.0% | 3.196 | 5.831 |
| fabric | 30 | trackdeform_official | 49 | 100.0% | 2.243 | 4.017 |
| fabric | 30 | alltracker_lifted | 49 | 96.4% | 36.119 | 9.204 |
| fabric | 30 | alltracker_native_depth_lifted | 49 | 96.2% | 13.882 | 3.851 |
| fabric | 30 | cotracker3_online_lifted | 49 | 96.5% | 22.240 | 7.149 |
| fabric | 30 | cotracker3_online_native_depth_lifted | 49 | 96.6% | 10.370 | 3.999 |
| fabric | 30 | tapip3d | 49 | 100.0% | 3.327 | 5.845 |
| fabric | 5 | trackdeform_official | 49 | 100.0% | 2.299 | 4.013 |
| fabric | 5 | alltracker_lifted | 49 | 97.6% | 32.571 | 8.324 |
| fabric | 5 | alltracker_native_depth_lifted | 49 | 97.3% | 15.507 | 3.898 |
| fabric | 5 | cotracker3_online_lifted | 49 | 97.8% | 13.729 | 5.594 |
| fabric | 5 | cotracker3_online_native_depth_lifted | 49 | 98.0% | 9.048 | 3.890 |
| fabric | 5 | tapip3d | 49 | 100.0% | 3.283 | 5.821 |
| cloth | 10 | trackdeform_official | 49 | 100.0% | 3.205 | 3.430 |
| cloth | 10 | alltracker_lifted | 49 | 84.4% | 78.140 | 20.256 |
| cloth | 10 | alltracker_native_depth_lifted | 49 | 86.0% | 22.281 | 3.699 |
| cloth | 10 | cotracker3_online_lifted | 49 | 82.0% | 112.292 | 30.137 |
| cloth | 10 | cotracker3_online_native_depth_lifted | 49 | 82.8% | 16.403 | 3.070 |
| cloth | 10 | tapip3d | 49 | 100.0% | 1.947 | 5.588 |
| cloth | 15 | trackdeform_official | 49 | 100.0% | 2.942 | 3.448 |
| cloth | 15 | alltracker_lifted | 49 | 84.3% | 77.984 | 20.259 |
| cloth | 15 | alltracker_native_depth_lifted | 49 | 85.9% | 16.036 | 3.089 |
| cloth | 15 | cotracker3_online_lifted | 49 | 82.2% | 116.150 | 30.007 |
| cloth | 15 | cotracker3_online_native_depth_lifted | 49 | 83.3% | 20.514 | 3.066 |
| cloth | 15 | tapip3d | 49 | 100.0% | 1.993 | 5.370 |
| cloth | 30 | trackdeform_official | 49 | 100.0% | 1.947 | 3.216 |
| cloth | 30 | alltracker_lifted | 49 | 84.5% | 92.364 | 23.359 |
| cloth | 30 | alltracker_native_depth_lifted | 49 | 85.7% | 34.802 | 6.354 |
| cloth | 30 | cotracker3_online_lifted | 49 | 81.6% | 106.335 | 28.988 |
| cloth | 30 | cotracker3_online_native_depth_lifted | 49 | 82.6% | 19.807 | 3.007 |
| cloth | 30 | tapip3d | 49 | 100.0% | 2.076 | 5.366 |
| cloth | 5 | trackdeform_official | 49 | 100.0% | 7.688 | 4.099 |
| cloth | 5 | alltracker_lifted | 49 | 85.3% | 81.623 | 21.087 |
| cloth | 5 | alltracker_native_depth_lifted | 49 | 86.1% | 16.712 | 3.090 |
| cloth | 5 | cotracker3_online_lifted | 49 | 83.6% | 94.517 | 27.214 |
| cloth | 5 | cotracker3_online_native_depth_lifted | 49 | 85.1% | 12.591 | 3.102 |
| cloth | 5 | tapip3d | 49 | 100.0% | 2.126 | 5.771 |

| Object | Input FPS | GPU method | Core throughput FPS | GPU |
|---|---:|---|---:|---|
| fabric | 10 | alltracker | 60.08 | NVIDIA L40S |
| fabric | 10 | cotracker3_online | 56.27 | NVIDIA L40S |
| fabric | 10 | tapip3d | 45.93 | NVIDIA L40S |
| fabric | 15 | alltracker | 64.57 | NVIDIA L40S |
| fabric | 15 | cotracker3_online | 59.18 | NVIDIA L40S |
| fabric | 15 | tapip3d | 47.89 | NVIDIA L40S |
| fabric | 30 | alltracker | 68.13 | NVIDIA L40S |
| fabric | 30 | cotracker3_online | 53.42 | NVIDIA L40S |
| fabric | 30 | tapip3d | 46.12 | NVIDIA L40S |
| fabric | 5 | alltracker | 49.00 | NVIDIA L40S |
| fabric | 5 | cotracker3_online | 48.24 | NVIDIA L40S |
| fabric | 5 | tapip3d | 34.84 | NVIDIA L40S |
| cloth | 10 | alltracker | 59.69 | NVIDIA L40S |
| cloth | 10 | cotracker3_online | 55.76 | NVIDIA L40S |
| cloth | 10 | tapip3d | 43.35 | NVIDIA L40S |
| cloth | 15 | alltracker | 64.00 | NVIDIA L40S |
| cloth | 15 | cotracker3_online | 57.65 | NVIDIA L40S |
| cloth | 15 | tapip3d | 45.25 | NVIDIA L40S |
| cloth | 30 | alltracker | 65.99 | NVIDIA L40S |
| cloth | 30 | cotracker3_online | 60.63 | NVIDIA L40S |
| cloth | 30 | tapip3d | 44.18 | NVIDIA L40S |
| cloth | 5 | alltracker | 44.85 | NVIDIA L40S |
| cloth | 5 | cotracker3_online | 48.63 | NVIDIA L40S |
| cloth | 5 | tapip3d | 35.62 | NVIDIA L40S |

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
