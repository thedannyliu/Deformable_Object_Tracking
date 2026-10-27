# World memory execution and experiment coverage

Authorized 2026-10-27. Execution branch: `research/world-memory-20261027`.
The [registered plan](PLAN_zh_TW.md) supplies scientific definitions. This ledger
records actual status; job submission never means scientific completion.

| Experiment | Required outputs | Status |
|---|---|---|
| E0 | Audited replay of PushT/Rope, parity, causality, operation/timing evidence | Completed; see E0_RESULTS.md |
| E1a/E1b | History lengths and matched fixed-slot read interventions | Completed120+36; independently audited; E1_RESULTS.md |
| E2 | Observation injection, object/background controls, output-only invariant | Completed84; full240-branch audit and protocol checks passed; E2_RESULTS.md |
| E3 | Paired physics GT, stable material IDs, clean/occlusion-trained baselines | 1600-source generation and shared-AE calibration in progress; released AE transfer failed |
| E4 | Frozen probes, action-only/current-image/last-seen/velocity/shuffle controls | Waiting for E3 |
| E5 | Counterfactual histories, swaps, round-trip, anchor rescue | Waiting for E3/readout calibration |
| E6 | Matched rigid/deformable, memory methods and compute/supervision controls | Waiting for E3–E5 |

## Original idea coverage

The original idea contains overlapping proposals. The following requirements are
retained explicitly so the main E0–E6 sequence does not silently omit them.

| Proposal in idea | Execution mapping |
|---|---|
| PushT and bimanual rope fixed-action pretrained replay | E0/E1, primary cam1/cam0; second rope camera is a grouped sensitivity control |
| History shortening, corruption, pre-occlusion anchor | E1/E5 |
| Output-only, observation injection, trained physical occlusion | E2/E3/E5; separate temporal protocols |
| Occlusion duration 0/5/10/20/40 and context-boundary tests | E2 pilot 4/9/18, E3–E6 extended 0/5/10/20/40 plus registered boundary values |
| Occlusion ratios 25/50/75/100 percent | E3–E6 controlled masks, measured visibility and fixed observation schedules |
| Static, moving, contact, self-occlusion | E3 motion strata; cloth/self-occlusion extension after rope audit |
| Rigid pose and deformable fixed-material-point GT | E3/E4; no tracker pseudo-GT |
| Latent state probes and action-only/last-seen controls | E4 |
| Same visible observations, distinct hidden states, memory swaps | E5 |
| Recurrent and object-centric memory, matched capacity/compute | E6; method experiments may be negative, not skipped by presuming success |
| Tracker memory and WM→tracker combined pipeline | E6 downstream arm, frozen tracker calibration and causal/offline access labels |
| Cloth-specific simulator/world-model extension | E6 extension; same-renderer feasibility first, alternate engine separately labelled |
| Other released tasks as transfer checks | E6 secondary pretrained task checks after primary sequence |

## Repository and resource policy

Implementation lives in `scripts/world_memory/`; frozen configurations in
`configs/world_memory/`; large artifacts in ignored `data/`, `checkpoints/`,
`results/` and `external/`. Existing research CLIs remain reproducibility APIs.
Use existing idle H200/H100 allocations first; acquire additional Slurm workers
for independent conditions or training seeds after smoke estimates. One process
per GPU; shared checkpoint/dataset downloads are serialized per artifact.
New GPU architectures need their own numerical/operation smoke before pooling
conditions. Paired conditions use the same hardware where practicable.

## Physical-state protocol fixed before test evaluation

The main simulator forecast is initialized from **observed visible RGB history
through frame31**, then runs natively from frame32 without further real RGB
injection. The baseline receives its effective last9 encoded observations;
recurrent methods may process the same earlier observations during burn-in.
This is declared history-conditioned forecasting, distinct from released
single-frame-from-zero replay in E0. It lets the model observe pre-occlusion
motion (including the moving-control impulse at20) instead of being asked to
predict an unobserved random disturbance. Future physical state is never supplied.

Clean/occluded conditions share physics, RGB history through31, robot commands
and source IDs. The sole action difference is the explicitly provided external
occluder schedule bit. Static, moving and contact strata remain separate; moving
and contact are the principal nontrivial state-prediction strata. Physical surface
identity may be unobservable in a short visible prefix; probe calibration and
longer-history/texture controls determine the interpretation of negative results.

Shared AE development checkpoint:500 steps, seed0,64 train sources per kind,
batch8, original IWS CTM autoencoder loss, warm-started from released rope AE.
Validation uses source-disjoint simulator val seeds only. This fixed shared AE
is used across matched dynamics conditions/seeds. Dynamics training uses the
registered600 train sources per kind; held-out test is not used for model choice.

Working commands, failures and job IDs: local `runbook/streams/world_memory_execution.md`.
Durable result tables and source-level denominators will be added here as each
stage passes. No completed experiments are claimed in this initial ledger.
