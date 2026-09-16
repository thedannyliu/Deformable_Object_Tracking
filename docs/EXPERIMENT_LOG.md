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

### Completed: frozen six-clip lifting

- Slurm CPU job `5836804` completed 12 runs (six clips × CoTracker3 online / AllTracker).
- All manually annotated visible positions had an in-bounds, positive cached depth sample. This is depth availability, not depth correctness.
- Maximum lift/project round-trip error: 0.0000207548 source pixels. The original 2D tracks, visibility predictions and metrics are preserved unchanged.
- Outputs: `results/3d_audit/six_clip_lifting/`; compact tables and hashes: `docs/experiments/2026-09-16/six_clip_lifting.*`.
- Four targeted lifting/geometry tests passed, including depth holes, out-of-image samples and nonidentity camera transforms.

### Data acquisition and submitted pilots

- Downloaded LSFOdyssey test archive (387,877,372 bytes): 90 sequences, 40 frames and 256 source points per sequence. Froze 20 pilot clips using source-group round robin before inference. Dataset playback metadata is 24 FPS; no physical real-time claim is made from it.
- Submitted two-sequence GPU smoke pilot `5836814`; initially pending scheduler priority. Controlled depth runs use fixed dataset cameras, no edge filtering in either condition, and one reference-derived depth scale estimated on frame zero and frozen. VGGT uses one 40-frame local pass, avoiding within-sequence chunk transitions in this short diagnostic.
- Downloaded official fabric, T-shirt and rope samples with Drive IDs and SHA256 hashes recorded. Upstream TrackDeform3D commit: `9920060a76f7d750f98e429bd1e0f172150c9ffa`. Independent Python 3.11 environment frozen in `trackdeform_requirements.txt`.
- Submitted T-shirt `5836816`, fabric `5836817`, rope `5836818` CPU pilots. T-shirt failed before tracking: our imported-driver wrapper initially omitted the CLI's 9×9 class-constant setup, leaving an 8×8 graph. Fixed the wrapper to reproduce CLI setup; this was an integration error, not tracker evidence. Original failure log retained.
- Important upstream evaluation caveat: successful-frame conditioning and omission of zero-valued errors can change averages. Preserve the upstream summary but also report explicit successful/total frames and means that include valid zero errors.

### Independent-reference availability correction

- The DOT live Dataverse catalog includes `C01-10.zip`, `C11-20.zip`, and `C21-30.zip`, despite the project landing page saying cloth is not ready. Downloaded only `C01-10.zip` (841,749,486 bytes) and the README.
- The release includes normal RGB views, camera calibration, indexed 2D/3D surface correspondences, and per-frame recovered meshes. It does not list native sensor depth.
- Initial C01 first-frame reprojection check: median 0.108 px, maximum 0.286 px. C02 has a large mismatch under the first attempted interpretation (median 411 px); investigate view ordering/scaling rather than silently fitting trajectories to GT. Files and scenes are not assumed interchangeable.
- A mesh-rendered depth evaluation would be explicitly labeled reference-derived geometry. No independent material-point tracking accuracy has yet been measured.
