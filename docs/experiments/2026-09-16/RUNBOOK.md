# Inference-only 3D audit: reproduction

Run from the repository root. New experiment records are in English. No training is performed. Large data, models, environments, predictions and media are excluded from Git; compact manifests, measurements and source code are tracked.

## Environments and data

- Neural inference: `.venv/bin/python` (existing PyTorch/CUDA environment; `requirements-lock.txt`).
- Official CPU tracker, evaluation and interactive reports: `.venv-trackdeform/bin/python` (`trackdeform_requirements.txt` in this directory).
- Official tracker: `external/trackDeform3D`, commit `9920060a76f7d750f98e429bd1e0f172150c9ffa`. Source was not modified. Our wrapper reproduces the driver's CLI graph constants.
- Official sample file IDs and hashes: `trackdeform_downloads.json`; data under `data/trackdeform_samples/input_data/`.
- LSFOdyssey: `data/LSFOdyssey/test/`, frozen selection in `lsfodyssey_manifest.json`. Use the same 20 selected clips; do not select clips based on tracker outcomes.
- DOT: `data/DOT/C01-10.zip`, Dataverse file 3425, SHA256 `13be7ab3556f7c84f8f4bd5a49e70d58bc3cb049851be527ca72f6baad6880bf`.
- Existing six clips: source locations and cached geometry hashes are recorded in `six_clip_lifting.json`.

## Commands

Submit substantial work through Slurm. The CPU wrapper requests eight threads; the GPU wrapper requests one L40S and two threads. The following are reproduction commands, not instructions to submit duplicate jobs while the current batch is running.

```bash
# Existing 2D tracks -> cached estimated 3D, preserving original predictions.
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/lift_cached_tracks.py

# Official first-300-frame cloth/fabric frequency, EE and timing experiments.
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/run_trackdeform_audit.py --object fabric
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/run_trackdeform_audit.py --object cloth
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/run_trackdeform_audit.py --object dlo --variants official:1 --repeats 1

# Full frozen pilot; current execution used smoke indices 0–1, then array 2–19.
sbatch --array=0-19%1 --time=00:10:00 scripts/run_3d_gpu.sbatch .venv/bin/python scripts/run_lsfodyssey_pilot.py --array-task

# Same initial graph nodes on the sensor samples; run after official CPU sweeps.
sbatch scripts/run_3d_gpu.sbatch .venv/bin/python scripts/run_sample_baselines.py --object fabric
sbatch scripts/run_3d_gpu.sbatch .venv/bin/python scripts/run_sample_baselines.py --object cloth

# Independent material coordinates with reference-derived input geometry.
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/audit_dot_cloth.py

# Depth resampling diagnosis, without rerunning models.
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/audit_reference_depth.py

# Generate overlays after model outputs exist.
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/render_3d_audit_overlays.py
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/render_sample_comparisons.py
.venv-trackdeform/bin/python scripts/summarize_3d_diagnostics.py
.venv-trackdeform/bin/python scripts/build_3d_audit_report.py

# Geometry, missing-output metric handling and existing project checks.
.venv/bin/python -m pytest -q tests
```

Runners skip complete cached runs. To deliberately change an inference protocol, use a new output namespace or explicitly move the old outputs before execution; do not overwrite results and retain their old provenance. Timing of cached predictions is not a new measurement. Pin each object's CPU host when comparing repeat timings, as in the execution log.

## What each experiment can establish

| Experiment | Reference | Valid conclusion | Key limit |
|---|---|---|---|
| Existing 3 + 3 clips | Sparse human 2D points | 2D correspondence quality and depth availability | Estimated depth does not create 3D GT |
| Official fabric/T-shirt/rope | Input cloud and graph edge lengths | Reproduction, shape consistency and measured throughput | No independent material identity; privileged mask/topology/EE inputs |
| LSFOdyssey | Released 2D/3D tracks and cameras | Effect of changing the supplied depth under this preprocessing | General synthetic scenes; supplied and resized depths have inconsistencies |
| DOT C01 | Fixed mesh triangle IDs and barycentric coordinates | Material error in one deformable diagnostic | Depth/masks come from reference mesh; PLY metric scale unverified |

All LSFOdyssey conditions share reference cameras and the same query protocol. Estimated depths receive one scale from frame zero, fixed for the whole sequence; predicted camera poses are discarded. This is a diagnostic privilege. The sensor-sample comparison instead provides all methods the same first-frame graph initialization; future sensor-depth holes are retained rather than dropping difficult boundary nodes.

The 5% depth-consistent LSFOdyssey stratum and DOT graph-role analysis were introduced after examining pilot results. They are explicitly exploratory. Source-group bootstrap intervals do not turn the development pilot into a held-out or confirmatory test. No model ranking, deformability causal effect, or forecasting-supervision improvement follows from these experiments alone.

## First-batch limits relative to the proposal

Native-rate CPU tracker timing has three repetitions per cloth/fabric sample. Neural baseline timing is one inference call per setting and includes its first update; repeated warmed GPU latency remains unmeasured. Throughput with cached/supplied geometry does not include upstream mask/depth production and must not be reported as end-to-end deployable RGB latency. LSFOdyssey primary tables report position accuracy on visible points; hidden-point TAPIP3D errors are retained separately, while reappearance-specific and visibility/AJ analyses are not part of these initial tables. DOT is a single material-reference diagnostic, not the full cloth benchmark.
