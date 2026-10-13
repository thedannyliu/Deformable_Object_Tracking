# Material identity pilot: initial findings

2026-10-12 initial snapshot, before human review. **Update: three reviewed events and six oracle runs are now complete; see [human-reviewed results](ORACLE_REVIEW_V1.md).** [Subsequent-motion follow-up](HORIZON_RESULTS_zh_TW.md) now limits the interpretation of short-window success. The sections below preserve the pre-review findings and candidate selection.

## Engineering checks

All 24 existing runs (six clips × four methods) passed query identity, source/protocol hashes, dimensions, timeline shapes, frame mapping and prequery checks. This is not visual validation of initial material placement or model execution. Maximum initialization coordinate residual across these runs is 1.760 working-image pixels.

## False-hidden counts on existing sparse visible GT

These are pooled **point-frame samples within each clip**, not event counts or independent trials. Locations may also be wrong; a visibility error alone does not establish the cause. No threshold tuning was performed.

| Clip | Visible GT | VGGT/TAPIP3D continuous | CoTracker3 online | BootsTAPIR | AllTracker |
|---|---:|---:|---:|---:|---:|
| aloha_high_ep000_5to10 | 79 | 26 | 28 | 35 | 41 |
| youtube_cloth | 642 | 59 | 217 | 361 | 223 |
| youtube_wipe_table | 49 | 4 | 25 | 25 | 48 |
| rigid_yellow_block | 109 | 21 | 15 | 9 | 14 |
| rigid_patterned_tray | 131 | 29 | 21 | 8 | 34 |
| rigid_rubiks_cube | 91 | 38 | 0 | 7 | 15 |

## Candidate event set

Nine reappearance candidates and three GT-derived control candidates. The original sparse transition is only a selection signal; every candidate is pending identity and timing review.

| Event | Point | Prepared anchor | Original source frame | Type |
|---|---|---:|---:|---|
| aloha_high_ep000_5to10_e1 | p1 | 80 | 330 | reappearance_candidate |
| aloha_high_ep000_5to10_e2 | p3 | 210 | 460 | reappearance_candidate |
| youtube_cloth_e1 | p4 | 96 | 96 | reappearance_candidate |
| youtube_cloth_e2 | p2 | 738 | 738 | reappearance_candidate |
| youtube_wipe_table_e1 | p1 | 120 | 120 | reappearance_candidate |
| youtube_wipe_table_e2 | p1 | 282 | 282 | reappearance_candidate |
| rigid_yellow_block_e1 | p3 | 51 | 91 | reappearance_candidate |
| rigid_yellow_block_e2 | p3 | 87 | 127 | reappearance_candidate |
| rigid_patterned_tray_e1 | p0 | 120 | 185 | reappearance_candidate |
| rigid_patterned_tray_e2 | p2 | 66 | 131 | motion_control_candidate |
| rigid_rubiks_cube_e1 | p0 | 72 | 72 | motion_control_candidate |
| rigid_rubiks_cube_e2 | p1 | 6 | 6 | stable_control_candidate |

## What is and is not established

- False-hidden and localization can now be inspected separately on the exact cached coordinates, including hidden predictions.
- Structural alignment checks reduce indexing concerns, but do not establish whether stationary predictions match the background, whether an input pixel is on the material, or whether a tracker skipped updates.
- No exact reappearance times, material-identity switch counts, recovery latencies or oracle improvements are claimed.
- Zero human-confirmed events are available in this new pack; the three-clip decision gate remains unmet. No GPU jobs were submitted.

## Artifacts and next action

Open the local [blind review](../../../results/material_identity_pilot_20261012/review.html) or extract the [offline review ZIP](../../../results/material_identity_pilot_20261012_blind_review.zip). After annotation, inspect [model diagnostics](../../../results/material_identity_pilot_20261012/diagnostics.html). Media are local, not shipped in Git.

Export the review JSON, validate it, and prepare the privileged requery campaign using [RUNBOOK.md](RUNBOOK.md). Uncertain events remain unconfirmed. The scripts do not turn v0 sparse labels into dense reference automatically.
