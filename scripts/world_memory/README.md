# World memory experiments

The [registered plan](../../docs/experiments/2026-10-27-world-memory/PLAN_zh_TW.md)
defines E0–E6; the [execution ledger](../../docs/experiments/2026-10-27-world-memory/EXECUTION.md)
distinguishes actual completion from planned work. This package owns the new
workflow; historical tracking CLIs remain at their original paths.

Create an isolated Python3.11 environment and install the locked environment:

```sh
uv venv .venv-iws --python 3.11
UV_CACHE_DIR=results/world_memory/bootstrap/uv_cache uv pip install --python .venv-iws/bin/python -r scripts/world_memory/requirements.lock.txt --extra-index-url https://download.pytorch.org/whl/cu126/ --index-strategy unsafe-best-match
.venv-iws/bin/python -m scripts.world_memory acquire --episodes 5
```

The pinned IWS checkout must be present at `external/interactive_world_sim`, commit
`3ba69b41d070d7a56e79c287da5b24a7d90742aa`. The lock includes that editable
installation and uses repository-relative paths. No robot hardware, W&B service
or manual keyboard interaction is required. Public source licenses remain in the
external checkout. Explicit FP32 math SDPA executes every attention operation.

Run `audit` inside Slurm, then freeze and execute a manifest:

```sh
.venv-iws/bin/python -m scripts.world_memory audit --task pusht --output results/world_memory/e0/new_attempt/pusht
.venv-iws/bin/python -m scripts.world_memory plan --config configs/world_memory/pretrained.json --output results/world_memory/pretrained_v1
sbatch scripts/world_memory/run.sbatch results/world_memory/pretrained_v1/code campaign --manifest /absolute/path/to/results/world_memory/pretrained_v1/manifest.json --task pusht --stages E1a E1b E2
```

The snapshot preserves the executed package while later stages are developed.
`WORLD_MEMORY_ROOT` points its I/O and upstream imports to the original repository.
Runs are paired within task/source/seed on the same GPU worker. Complete caches
are reused only after manifest and artifact hashes match. Incomplete attempts
are retained and require explicit reconciliation or a new campaign directory.

Real-task conditioning is reconstructed from measured robot joints using the
official conversion function and independently checked URDF kinematics. It is
labelled as measured-pose conditioning, not raw action-command deployment.
RGB agreement is reported separately from physical-state accuracy.

## Current entry points and cohorts

The canonical primary worker configuration is
`configs/world_memory/formal_pipeline.json`; numerical and statistical rules are
in [STATISTICAL_PROTOCOL.md](../../docs/experiments/2026-10-27-world-memory/STATISTICAL_PROTOCOL.md).
It maps valid raw data, frozen training checkpoints, readouts and output roots.
Primary rigid uses **V3 planar XY/yaw**. Rope uses **V1 articulated geometry**.
Rigid V1 and cylindrical V2 failed physical checks and are retained as negative
evidence; historical configuration files are retired from new live-code plans.
Original snapshots/commits reproduce historical attempts without renaming paths.

The E6 metadata inventory accepts multiple forecast roots without changing old
cache paths or historical `final-report` completion gates:

```sh
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -m scripts.world_memory.memory_cohort --config results/world_memory/formal_pipeline_code_v4/formal_pipeline.json --forecast-root results/world_memory/formal_pipeline_v1/e6/forecasts --forecast-root results/world_memory/e6_recovery_20261028/forecasts --output results/world_memory/e6_inventory_new_attempt
```

It checks the full 19,800-case grid, checkpoint and score hashes, identities,
window coverage and operation receipts; identical aliases count once and
conflicting completed copies fail. `cases.csv` records selected paths and
declared prediction hashes, while `missing.csv` retains every missing case.
**This does not hash/recompute prediction arrays or certify numerical results.**
Independent readback is still required. Incomplete coverage produces an
`incomplete` report, and an active producer makes this a sequential observation,
not an atomic point-in-time snapshot. Existing output directories are never
overwritten. See the [dated recovery record](../../docs/experiments/2026-10-27-world-memory/E6_RECOVERY_20261028_zh_TW.md).

| Layer | Modules | Responsibility |
|---|---|---|
| Provenance and acquisition | `core`, `acquire`, `data`, `iws` | Hashes, immutable snapshots, pinned artifacts, native model and input boundaries |
| E0–E2 | `rollout`, `campaign`, `evaluate`, `protocol_audit`, `report` | Replay/parity, fixed-slot interventions, observation injection and image diagnostics |
| Physical reference | `sim`, `physics_preflight`, `sim_audit` | Fixed material IDs, model-independent physical bounds/solver/source checks |
| Native training | `training`, `training_campaign`, `precision_audit`, `sim_evaluate` | Shared codec, matched dynamics, executed attention/gradient evidence |
| State readout | `features`, `forecast`, `probes`, `generated_probes`, `state_evaluate` | Native features, future-input isolation, separate reference/generated probes and controls |
| Causal/method experiments | `counterfactual`, `memory`, `memory_evaluate` | Matched hidden worlds, swaps/anchors/roundtrip, FF/GRU/slots in actual closed loop |
| Campaign and review | `readiness`, `pipeline`, `final_report`, `cohort_audit` | CPU prerequisite gates, E4→E5→E6 order, source-level statistics and independent output checks |
| Original-plan completion | `counterfactual_supplement`, `rigid_pose`, `visual_review`, `validation_competence` | L18 and sampling-noise controls, fixed-ID planar pose, declared-source overlays and validation-only competence checks |
| Independent saved readouts | `readout_audit` | All E4 val/test scalar/image windows, primary E5 recipient/donor/sham readback, frozen H1 validation-only selection and source-unit statistics |
| Trajectory/cost diagnostics | `physical_metrics`, `cost_profile` | Fixed-ID per-point/geometry/reappearance readback, matched-device core/render/readout latency and VRAM |
| Separate extensions | `secondary`, `transfer`, `cloth`, `cloth_campaign` | Ratio, downstream 2D tracking, released-task sensitivity and self-occluding sheet cohort |
| Scheduling and collection | `submission`, `job_watch`, `secondary_audit`, `secondary_report` | Quota-aware exact-request resumption, immutable registries, independent prediction/identity/operation readback and audited reports |

All interfaces are subcommands of `python -m scripts.world_memory`; use `--help`
or `<command> --help`. GPU work uses `run.sbatch`, CPU preparation/reporting uses
`run_cpu.sbatch`. Working logs, code snapshots and bulk artifacts remain ignored.
Shareable protocols/results stay under one dated documentation directory.

The primary configuration is frozen at
`results/world_memory/formal_pipeline_code_v4/formal_pipeline.json`.
Retained rope seed2 uses that code snapshot; other workers use
`results/world_memory/phased_pipeline_code_v1`, which changes phase control while
retaining the same numerical algorithms. Exact job commands are registered in
`results/world_memory/primary_jobs_v2.json`. Their authoritative stage status is
`results/world_memory/formal_pipeline_v1/workers/`; individual stage records are
under `stages/`. The CPU collection job promotes result tables only after all
workers and independent hash/identity/position checks pass. Secondary cloth,
ratio, transfer and downstream tracker arms keep separate completion records.
The old dispatcher6627269, monitor6625682 andcollector6625683 failed at the
300GiB quota interruption; their snapshots/registrations are retained. Recovery
requests live in `results/world_memory/storage_recovery_20261027/resumed_jobs.json`.
The latest prepared extension snapshot is `secondary_dispatch_code_v4`
(commit1f8b4be), not submitted. Primary audit, completed E6 cost profiles and
adequate output reservations remain required before the40-experiment graph.
H100/H200 useice-gpu explicitly; tracker has8arms/320cases perkind, including
output-maskedWM_L0. The cloth corrected query manifest retains original pointIDs
and physics, while accurately describing5edge/3interior vertices.

`profile-cost` has completed both kinds onH200 steps6626706.4/.5; see
`docs/experiments/2026-10-27-world-memory/E6_COST_PROFILES.json`.
`trajectory-metrics` reads completed saved predictions, preserves missing-position
failures, and reports fixed-ID vs geometry-only errors separately. Sustained
accuracy uses15known clean-visible GT steps,5consecutive correct predictions and
10-frame restricted censoring; native forecasts receive no newRGB after31.

`formal-pair --phase E6-train-{ff,gru,slots}` executes only the registered
2000-step fit and completed training stage; validation/test remain separate.
All18primary memory fits have now passed checkpoint/stage/source-record hashes.
Threeintegration tests assert these phases never invoke evaluation or altersteps.
`audit-readouts` runs onCPU and recomputes E4/E5 saved scores without changing
models. `collect-readout-audits` requires both kinds passed before collecting the
frozenH1family; E6/H2/H3 andextensions retain separate completion requirements.
### Foundation diagnosis after visual validity review

`foundation-check --config CONFIG --output OUTPUT --kind rope --ffmpeg FFMPEG`
compares current-image AE reconstruction, actual-past9 teacher-forced one-step
prediction and original-prefix open-loop prediction. It fixes training seed0,
sampling0 and the lowest numeric **validation** source per static/moving/contact
regime, tests clean/occlusion-trained checkpoints and L0/L18, and records all64
target frames32..95. AE and teacher-forcing receive privileged observations and
are diagnostic controls, not competing memory methods. The first one-step/native
latent must match exactly; runtime operation counts and all artifact hashes are
checked. Original model/source/forecast paths are read-only. Position/contact/
deformation references are evaluated after prediction arrays are saved. Pixel,
object-color and orange-tool-color metrics diagnose rendering; color masks are
not independent tracking labels. This command does not validate natural
occlusion, memory capacity or material identity generalization.

`train --dynamics-checkpoint RELEASED_CKPT` optionally preserves all compatible
released dynamics tensors and explicitly remaps its8D action projection to the
simulation7D input. The mapping copies normalized XYZ-role columns, holds released
gripper inputs at normalized0 and initializes the new occluder column at0.
`initialization.py` rejects any other key/shape mismatch. The default training
interface retains scratch dynamics. This option retains the same shared adapted
AE and simulation train-only normalizer; latent coordinates/world frames are not
thereby calibrated. It is a warmstart followed by fine-tuning, not unchanged
pretrained inference. Development-only matched settings are registered in
`configs/world_memory/pretrained_adaptation.json`; baseline visual competence
must be established before new memory-method comparisons.

`natural-pilot --output OUTPUT` is a renderer-free development gate for a fixed
noncolliding3D baffle. It preserves all15prespecified candidate/seed results,
compares physics with/without the baffle, checks a contiguous hidden interval and
reappearance, and measures actual material motion/deformation. Eight-query
geometric box coverage is not renderer pixel visibility. Development seeds40000–
40002 are not formal held-out sources. No learned model is evaluated by this CLI.
