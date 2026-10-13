# Subsequent-motion diagnostic

2026-10-12. User identified that the original 16-frame follow-up may not include
substantial subsequent movement. This protocol extends the same three confirmed
anchors to each clip's final frame, once, without additional GT resets. Six model
runs (AllTracker and CoTracker3); Slurm 6227579. No training.

## Short-window limitation measured before full-horizon results

| Event | Dense duration | Maximum displacement from anchor (256-normalized px) | Stationary-anchor PCK@4 |
|---|---:|---:|---:|
| Paper towel | 0.320 s | 2.42 | 100% |
| Shirt | 0.533 s | 0.88 | 100% |
| Wiping | 0.533 s | 21.40 | 56.25% |

A fixed-anchor control returns the provided anchor coordinate on every subsequent
frame and predicts visible everywhere. It has no image tracking. Its high score
on towel/shirt means short-horizon PCK alone does not demonstrate tracking of
subsequent motion. Wiping moves about 79.6 working-image pixels end-to-end, but
its 16-frame review still does not cover the later wiping strokes and occlusions.
Displacement is image-space movement, not deformation, path length, or speed.

## Conditions and evidence separation

- Original cached baseline: original query set and start, through clip end.
- Privileged requery: same human-reviewed single point and anchor as the short
  experiment; track continuously from anchor through clip end.
- Stationary anchor: always return the supplied anchor and visible status.

Score the reviewed first 16 frames separately. Beyond them, use only original v0
samples for the same point ID; preserve ambiguous/hidden states, with no position
interpolation. Original v0 tail identities and sidedness have **not** been newly
adjudicated under the review's definitions. Tail metrics are exploratory and must
not be described as dense or material-identity-certified results.

Report all later labels, then visible-label subsets by displacement from the
reviewed anchor: <4, 4–16, >=16 in axis-wise 256-normalized pixels. Thresholds are
exploratory diagnostic bins selected before full-horizon outcomes were read.
These are displacement bins, not motion-speed or deformation classes; a point
can move substantially and return near its anchor.

Report PCK, finite EPE/coverage, false-hidden and false-visible denominators,
including predictions marked hidden in visible-GT position scoring. No inference
about exact failure/recovery latency is possible between sparse samples. Do not
count neighboring frames as independent trials.

## Interpretation gate

Only claim short-horizon localization recovery for the initial experiment.
Longer-run tracking claims require movement beyond the stationary control and
separate evidence across later occlusion/reappearance. Full-horizon requery
matches clip end with the baseline but still changes history, start and query
count. It does not isolate a memory mechanism. Changes in short-window scores
between short and full inference also indicate temporal-context sensitivity.

Later difficult intervals may need blind identity/position adjudication. Preserve
existing 17-frame reviews; do not ask the reviewer to redo completed labels. Do
not choose new evaluation samples based on which predictions look successful.

## Commands

```sh
.venv/bin/python scripts/run_event_oracle.py \
  --pack results/material_identity_pilot_20261012/events.json \
  --review results/material_identity_pilot_20261012/event_review.json \
  --output results/material_identity_oracle_full_v1 --horizon clip_end
sbatch scripts/run_event_oracle.sbatch results/material_identity_oracle_full_v1/campaign.json
.venv/bin/python scripts/score_event_horizon.py \
  --campaign results/material_identity_oracle_full_v1/campaign.json
```
