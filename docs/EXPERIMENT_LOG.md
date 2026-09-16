# Experiment log

## 2026-09-16 — Authorized inference-only 3D audit

The user approved execution, with Git and English documentation. No tracker or world-model training is authorized by this phase's protocol. The initial batch covers the existing six annotated clips, official TrackDeform3D samples, a 20-clip LSFOdyssey depth-control pilot, frame-rate sensitivity on fabric/T-shirt, and a minimal independent-reference availability check.

### Starting state

- The workspace had no top-level Git repository. Initialized `main`; existing external repositories retain their own histories.
- Existing code, configuration, documentation and tests are recorded as the baseline. Large datasets, checkpoints, generated media and environments remain outside Git. New compact experiment manifests and tables will be recorded under `docs/experiments/`.
- Six human-annotated development clips: three deformable and three rigid, single-annotator sparse 2D reference. Existing scores do not validate metric 3D coordinates.
- Existing executed RGB baselines include AllTracker and CoTracker3 online. CoWTracker is a separate proposed method, not an existing executed baseline.
- Cached VGGT depth/cameras are available for all six clips. Existing checkpoint and inference caches will be reused where possible.
- No Slurm jobs were running at the start of this phase.

### Protocol

1. Lift existing AllTracker/CoTracker3 predictions using the exact cached VGGT geometry. Preserve original query IDs, timestamps and 2D predictions. Flag invalid/out-of-image depth samples, retain visibility separately, and quantify round-trip projection error. Geometry is uncalibrated; do not report millimeter accuracy.
2. Reproduce TrackDeform3D fabric, T-shirt and rope samples. Record raw tracks, initialization/restarts, sensor geometry, masks and EE usage; shape agreement is not material-point accuracy.
3. On LSFOdyssey, fix dataset cameras and compare TAPIP3D versus AllTracker lifting, each with estimated versus reference depth. Use shared preprocessing and no accidental GT query-depth injection. First-frame-only scale calibration is an explicitly privileged diagnostic.
4. Measure core and end-to-end timings separately. Compare actual 30/15/10/5 FPS inputs at common timestamps; offline lookahead/smoothing must not be called real-time latency.
5. Independently audit DOT/VR-Folding availability before claiming material-point accuracy for TrackDeform3D. Do not treat a tracker-generated trajectory or nearest-surface error as independent trajectory GT.

### Execution record

Implementation, job IDs, errors, corrections and measured results will be appended below as they occur. No new experimental result is claimed in this initial entry.
