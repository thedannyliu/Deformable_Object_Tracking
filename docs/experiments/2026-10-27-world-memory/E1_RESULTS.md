# E1 temporal context and fixed-slot intervention results

Completed 2026-10-27: **120 E1a +36 E1b branches**, independently audited against
the frozen manifest and every prediction/RGB/metric/run/video hash. Source frames
and scores were reconstructed independently; missing outputs would fail the audit.
Package version `4ce1842`; results under `results/world_memory/pretrained_formal_v1`.

## Temporal context

Each task uses five public mini-val development episodes, three paired sampling
seeds and the same native generated prefix0–31. Forecasts cover frames32–95.
All four histories within a source/seed run on the same GPU worker. Each source
is averaged across seeds before task-macro averaging.

| Effective history | PushT RGB MSE | Rope RGB MSE |
|---|---|---|
| 1 | 0.0114554 | 0.0098875 |
| 2 | 0.0058624 | 0.0079881 |
| 5 | 0.0037586 | 0.0051723 |
| 9 | 0.0024794 | 0.0031976 |

More context improves average observation prediction in this tested setting.
Truncation also shortens action history, so this is a joint temporal-context
intervention. It does not isolate visual memory, prove accurate hidden physical
state, or establish that deformable objects require more capacity than rigid ones.
The task models, actions and training data differ.

Source-level paired bootstrap intervals for H1−H9 MSE are exported in
[E1_ANALYSIS.json](E1_ANALYSIS.json), with seed0 and2,000 resamples. These intervals
describe five development episodes, not held-out object or task generalization.

## Fixed-slot, fixed-action one-step intervention

Each task uses two episodes ×three seeds. The latest latent, all action slots,
positional indices, total history size and sampling noise remain fixed. Only the
oldest four of nine slots change. Predictions are for source frame32 only.

| Intervention | PushT RGB MSE | Rope RGB MSE |
|---|---|---|
| Self replacement / sham | 0.0011871 | 0.0029476 |
| Replace older slots with latest latent | 0.0014152 | 0.0028313 |
| Matched perturbation before channel normalization | 0.0011803 | 0.0029723 |

All sham outputs exactly match the corresponding native H9 first-step latent.
Older-slot replacement worsens PushT and slightly improves Rope on this small
development subset; noise effects are small and do not show a uniform direction.
Perturbation sensitivity is not sufficient evidence of an object-memory mechanism.
Single-step and64-step scores have different horizons and must not be compared
as if they were the same outcome.

Machine-readable condition/source counts: [E1_SUMMARY.csv](E1_SUMMARY.csv).
The full local independent audit is `pretrained_formal_v1/e1_audit/report.json`.
E2 observation injection and the simulation physical-state experiments are
separate experiments with different information access.
