# Human-reviewed oracle requery pilot

**Follow-up correction:** stationary-anchor PCK@4 is also 100% for towel/shirt in this short window. Full remaining-clip evaluation does not sustain the short-window success; see [subsequent-motion results](HORIZON_RESULTS_zh_TW.md).

Three human-reviewed development events; two models per event. This is privileged GT requery, not a deployable tracking improvement.

| Event | Model | EPE256 baseline → oracle | PCK@4 baseline → oracle | False hidden baseline → oracle |
|---|---|---:|---:|---:|
| aloha_high_ep000_5to10_e1 | alltracker | 22.01 → 1.11 | 0.0% → 100.0% | 16/16 → 0/16 |
| aloha_high_ep000_5to10_e1 | cotracker3_online | 18.95 → 0.82 | 0.0% → 100.0% | 16/16 → 0/16 |
| youtube_cloth_e1 | alltracker | 0.90 → 0.92 | 100.0% → 100.0% | 0/16 → 0/16 |
| youtube_cloth_e1 | cotracker3_online | 0.56 → 0.56 | 100.0% → 100.0% | 0/16 → 0/16 |
| youtube_wipe_table_e1 | alltracker | 35.91 → 0.89 | 0.0% → 100.0% | 16/16 → 0/16 |
| youtube_wipe_table_e1 | cotracker3_online | 29.42 → 0.73 | 0.0% → 100.0% | 16/16 → 0/16 |

Each row scores the same 16 human-visible frames after its anchor; the provided anchor is excluded. Position error includes predictions marked hidden. PCK@4 uses strict distance <4 after each axis is scaled to 256. EPE is the mean finite position error; verify finite coverage in comparison.json.

![Per-frame position error](../../../results/material_identity_oracle_review_v1/comparison.png)

## Scope and limitations

- All 48 reviewed follow-up labels are visible; these windows do not test hidden-GT accuracy or a subsequent occlusion.
- Paper towel uses surface_side; shirt and wiping use through_thickness. Do not pool these as one identity convention.
- The original cached baseline retains its original temporal context and query set. Oracle resets history at a later human-provided location, uses a single reviewed query, and truncates follow-up. These changes are confounded.
- Three selected development events and one reviewer do not establish generalization, statistical significance, or a new method.
- Localization/visibility scores do not independently certify material identity or count identity switches.

## Provenance

- Slurm job: 6227399
- Code commit at preparation: f96637e8e63c266eeb4a9cc7ceef3a2092106894
- Review SHA256: 9e1bf6e18f03c3930e0c5d5f3d89c34d9491929db6a11b3366374c4742ff7b74
- Pack ID: 1eb5607da2bf29a87af7d13d2c027ec8d6471300fd5dfdddbadf507e2ddfbf24
- Full commands, configurations and checkpoint checks: campaign.json and each model run/run.json.

## Interpretation and next experiment

Paper towel and wiping recover accurate short-horizon localization and visible predictions in both models after privileged requery. Shirt was already accurate and is not evidence of recovery improvement. These results motivate an automatic reappearance/localization proposal, but do not isolate a memory defect, prove that visibility alone is responsible, or show robustness to later deformation. Next use matched temporal horizons and query sets, add an original-query truncated-context control, and evaluate automatic proposals without future GT on additional reviewed events and held-out sources.

Reviewed anchors (prepared/source): towel 77/327, shirt 93/93, wiping 120/120. All 17 labels per event are visible; the 16 following frames are scored. Human review remains local and unchanged. Slurm 6227399 completed with exit 0:0 in 3m18s on NVIDIA L40S.
