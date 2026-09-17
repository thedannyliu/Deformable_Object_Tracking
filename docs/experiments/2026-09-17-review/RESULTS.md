# Results — PhD progress-review extension

**Correction:** SpatialTrackerV2 results below describe an invalid FP32 attention execution path and must not be interpreted as model performance. See [execution correction and rerun](../2026-09-17-l40s/SPATIAL_CORRECTION.md). Other methods are unaffected. Historical values are retained for audit.

No tracker or world-model training. 32 additional completed inference runs: CoWTracker 14, SpatialTrackerV2 8 plus 8 identical mask controls, and 2 TrackDeform3D edge-force ablations. Setup failures and resource-driven configurations are preserved in EXECUTION_LOG.md. These are development-scene diagnostics, not a new held-out benchmark.

## Six-clip 2D comparison

Equal clip weighting; δ is mean PCK at 1/2/4/8/16 pixels after coordinate normalization to 256×256. AJ additionally uses each release’s visibility rule. No threshold tuning.

| Method | Deformable δ / AJ (%) | Rigid δ / AJ (%) | Rigid − deformable δ (pp) |
|---|---:|---:|---:|
| vggt_tapip3d_progressive | 15.66 / 7.59 | 45.48 / 27.39 | 29.82 |
| vggt_tapip3d_continuous | 21.70 / 13.09 | 59.08 / 36.94 | 37.38 |
| cotracker3_online | 32.65 / 25.74 | 64.44 / 46.40 | 31.79 |
| bootstapir | 34.99 / 22.38 | 62.41 / 48.09 | 27.42 |
| alltracker | 35.55 / 27.22 | 61.92 / 45.90 | 26.37 |
| cowtracker | 38.14 / 26.54 | 71.16 / 52.28 | 33.03 |

CoWTracker uses the documented 16-frame window, 560-wide input and FP16 V100 configuration, not the release-default 100-frame window. The original five configurations retain positive descriptive rigid/deformable gaps after leaving out any one clip and after removing the wiping clip. These unpaired clips do not isolate deformation from texture, occlusion, size, speed or scene distribution.

## DOT native 3D or strict-depth-lift comparison

GT material identity is fixed by triangle/barycentric binding. PCK uses 2% of initial graph bounding-box diagonal, with missing points counted as failures. EPE averages finite GT-visible samples; units are unverified PLY units. Initial frame excluded.

| Scene | Method | Material EPE ↓ | PCK₂% (%) ↑ | Coverage (%) ↑ |
|---|---|---:|---:|---:|
| C01 | TrackDeform3D | 1.610 | 88.32 | 100.00 |
| C01 | TAPIP3D | 1.505 | 93.20 | 100.00 |
| C01 | AllTracker | 1.766 | 77.81 | 91.27 |
| C01 | CoTracker3 online | 1.523 | 83.12 | 92.74 |
| C01 | CoWTracker | 1.061 | 90.45 | 92.67 |
| C01 | SpatialTrackerV2 | 44.909 | 3.57 | 100.00 |
| C05 | TrackDeform3D | 1.738 | 88.89 | 100.00 |
| C05 | TAPIP3D | 1.002 | 99.44 | 100.00 |
| C05 | AllTracker | 0.682 | 92.90 | 92.90 |
| C05 | CoTracker3 online | 0.926 | 94.02 | 94.02 |
| C05 | CoWTracker | 0.385 | 90.69 | 90.69 |
| C05 | SpatialTrackerV2 | 39.853 | 2.87 | 100.00 |

## Depth sampling can reverse an apparent tracker ranking

Frozen 2D tracks, same reference depth. A single fixed 1.5-native-pixel nearest-valid fallback is used only if nearest depth is invalid; the predicted ray is unchanged. No GT-based depth selection or radius sweep. This is an adaptive follow-up.

| Scene | 2D method | Strict / nearest / bounded PCK₂% (%) | Bounded EPE | Bounded coverage (%) |
|---|---|---:|---:|---:|
| C01 | AllTracker native 2D | 77.81 / 80.29 / 85.24 | 1.706 | 98.90 |
| C01 | CoTracker3 online native 2D | 83.12 / 86.29 / 89.98 | 1.481 | 99.63 |
| C01 | CoWTracker native 2D | 90.45 / 94.54 / 97.52 | 1.039 | 99.93 |
| C01 | SpatialTrackerV2 native 2D | 69.73 / 72.14 / 74.80 | 3.420 | 99.28 |
| C05 | AllTracker native 2D | 92.90 / 97.92 / 100.00 | 0.698 | 100.00 |
| C05 | CoTracker3 online native 2D | 94.02 / 98.32 / 100.00 | 0.906 | 100.00 |
| C05 | CoWTracker native 2D | 90.69 / 95.87 / 99.91 | 0.406 | 99.91 |
| C05 | SpatialTrackerV2 native 2D | 89.66 / 93.39 / 95.10 | 1.651 | 99.91 |

This rejects a correspondence-only reading of the original 3D ranking. It does not establish that a nearby visible depth belongs to an occluded material point. Both DOT scenes are nearly fully visible and use reference-derived depth.

## Structural prior and material identity

| Scene | Edge force | Edge rest-length RMSE | Material EPE | PCK₂% (%) |
|---|---|---:|---:|---:|
| C01 | .5 (official) | 1.760 | 1.610 | 88.32 |
| C01 | 0 (ablation) | 7.204 | 6.374 | 51.12 |
| C05 | .5 (official) | 1.795 | 1.738 | 88.89 |
| C05 | 0 (ablation) | 8.508 | 14.328 | 18.95 |

The edge prior improves independent material-point error, not only its own shape objective. Nevertheless, TrackDeform3D residual squared-error energy is 99.88% / 99.91% tangential to the local GT surface normal, while mean nearest-surface distance is only 0.042 / 0.036. Geometry constrains the surface but does not uniquely determine identity along it. Tangent components are local-plane diagnostics, not geodesic distances. A fixed permutation of the GT point set preserves unordered point-set geometry while corrupting identity; this evaluator-only control is not a tracker or physical failure simulation.

## SpatialTrackerV2 branch diagnosis

The fixed-camera, supplied-geometry mode produces native 2D EPE 1.70 / 0.95 px@256, versus 10.83 / 20.08 after projecting its native 3D. Initial 3D query output is already displaced by 18.64 / 22.31 PLY units. Camera matrices are identity and returned intrinsics agree with supplied values. The conversion follows the official demo. Native-2D lifting gives substantially better 3D scores (table above), so poor native 3D output must not be described as simply poor 2D correspondence. This mode/configuration does not test the complete monocular geometry pipeline or establish general model weakness. Adding the validity mask is bitwise identical because the supplied-depth branch already constructs that mask; this is a verified no-op, not a successful intervention.

## Temporal frequency, cost, and visibility evidence

Input-stride comparisons use the same 19 post-query timestamps for all methods. DOT capture FPS is unverified. The earlier nominal 30→5 Hz T-shirt sample showed edge RMSE 1.95→7.69 mm, but DOT does not show the same universal material-tracking collapse. Shape error, material identity and sequence motion matter. Processing FPS is separately recorded; CPU, V100 and L40S runs have different timing scopes and cannot be treated as a controlled speed ranking or online latency measurement.

The original sparse references contain 22 hidden-to-visible annotation transitions in deformable clips and only 3 in rigid clips. These cannot support a balanced occlusion-recovery ranking or identify exact recovery latency. DOT is almost entirely visible.

## World-model implication and limits

Official-basis, no-training spline fits retain the teacher errors: D=10 GT fitting EPE is 0.337 / 0.225; fitting the four frozen teachers does not remove their material error. More control points reduce GT compression error, but this is not full TraceExtract preprocessing or a trained world-model test.

The supported research direction is reliable, identity-consistent partial supervision with explicit geometry validity, evaluated against strong simple lifting baselines. A shape prior is useful but insufficient. We have not established deformation itself as the sole cause, nor that trace error is mu0’s main capability bottleneck. The decisive downstream intervention remains matched-data, matched-budget labels × regularization training on an independent scene split.

## Validation and deliverables

- Existing evaluation tests: 23 passed. New numerical diagnostics verify coordinate round-trip, affine spline recovery, missing-anchor rejection, finite-coverage/PCK handling and orthogonal energy decomposition.
- CoW scheduling parity is checked against the official windowed implementation on four frames; final adapted outputs agree exactly in all completed parity checks. All active model parameters load strictly; inactive SpatialTracker stage-2 keys are explicitly audited.
- `completion.json` records all 32 predictions and SHA256 hashes. `slide_provenance.json` hashes the numerical slide sources.
- Editable PPTX, PDF layout preview, HTML preview and two embedded H.264 comparison videos: `results/phd_progress_20260917/`. The PDF is not a native Office export.
