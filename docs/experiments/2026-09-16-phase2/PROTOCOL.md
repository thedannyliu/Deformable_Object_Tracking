# Phase 2: geometry and material identity interventions

User authorized all proposed P0–P3 experiments. No training. Prior batch and source checkpoints remain frozen; new outputs use `results/3d_audit_phase2/`. This protocol is recorded before new model inference. All new documentation is in English.

## P0: reference depth preprocessing and initialization

Use all 20 previously frozen LSFOdyssey development clips. Keep RGB, camera matrices, queries, checkpoint, support grid and precision unchanged. Run TAPIP3D with four inputs: original bilinear reference depth, nearest-exact reference depth, boundary-aware reference depth, and the previously scaled VGGT depth. All four receive the identical first-frame dataset 3D query positions, explicitly a privileged initialization diagnostic; no future trajectories enter inference. Compare the bilinear/common-initialization run to its frozen predecessor to separate initialization changes from subsequent depth changes.

Boundary-aware resizing uses bilinear interpolation in locally smooth valid depth and nearest-exact sampling where the contributing source neighborhood has >5% relative depth span or missing depth. Threshold is fixed before inference. Missing depths remain missing. This is a simple baseline, not a novelty claim. Score full GT-visible/valid points, PCK including missing predictions as failures, finite coverage, EPE median/mean/P90 and 2D delta average. Also report a depth-boundary stratum defined from reference geometry, not model failures. Report source-group paired differences; the 20 clips remain development data.

## P1: common material-reference comparison

Audit all ten already downloaded DOT cloth scenes at frames 1–120 before selecting compatible scenes. Require stable mesh topology, positive camera-space depth, fixed TXT-to-PLY scale, matching image/calibration dimensions and source-pixel reprojection P99 <2 px. Do not fit calibration to tracker predictions. Select all scenes passing the strict unmodified-coordinate gate; document rejected scenes. A separate diagnostic may inspect release coordinate scaling but must not silently turn it into benchmark GT.

On accepted scenes, compare official observation-only FabricTrackerFull, TAPIP3D, AllTracker + native reference depth, CoTracker3 + native reference depth, and a static-in-world baseline. Use the same initial graph nodes. Bind material GT only once using initial triangle IDs/barycentric weights. Reference mesh provides depth/masks; normal RGB is used by neural trackers. This is privileged reference-derived geometry, not an independent sensor benchmark. Use PLY units, not millimeters. Report material EPE on all valid nodes and visible nodes separately, coverage and 2D error. Visibility is evaluated from the reference mesh z-buffer, never predicted visibility.

Implementation settings frozen before DOT neural inference: TAPIP3D uses boundary-aware depth at 512×416, divided by the first-frame positive-depth median; query coordinates use the same scalar and predicted coordinates are converted back to PLY units for scoring. This avoids assuming PLY units are meters; scale sensitivity remains a limitation. Native-depth lifting uses the 612×512 prepared reference geometry, matching the graph tracker. Visibility permits 0.2% relative depth tolerance against the nearest positive z-buffer depth in the surrounding 2×2 pixels. Also report EPE divided by the fixed initial material-graph bounding-box diagonal and relative PCK at 1/2/5/10%, so raw PLY units are not silently pooled across scenes. GT-2D lifting is an evaluator-only control. TAPIP3D's existing automatic depth ROI remains part of the depth-conditioned inference pipeline and is recorded per run.

## P2: corner mechanism

Compare the unmodified official tracker against an ablation that suppresses only the corner re-detection replacement during tracking; initialization, contour projection and geometry optimization remain unchanged. No frozen-position constraint is added. Preserve the same initial material binding. Score the first update, later errors, corner/boundary/interior groups, shape edge error and runtime, with the static baseline. A negative result is an experiment result, not a reason to tune on the same scenes until it wins.

## P3: frame stride

On the same accepted DOT scenes and the same first 120 source frames, run strides 1/2/3/6 for official tracking, the corner ablation and the three neural baselines. Keep initial query identities fixed. Compare common source timestamps without interpolation; report material EPE and coverage, plus all-processed-frame metrics. Source FPS is unverified, so label stride rather than inventing physical FPS. No independent sample count is assigned to points within the same scene.

## Execution and completion

Run the DOT geometry gate first, CPU tracking independently of GPU P0, then the DOT neural comparisons. Record scheduler IDs, integration failures, exact upstream/source hashes, input identities, compact JSON/CSV, English interpretation, and GT/prediction overlays. No original result is overwritten. Complete all feasible branches, and report any dataset gate failures explicitly instead of claiming unperformed comparisons. Final conclusions distinguish mechanism evidence, post hoc observations, and remaining limitations.
