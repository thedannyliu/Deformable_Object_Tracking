# E2 observation injection diagnostics

Completed 2026-10-27: **84/84 E2 branches**, together with the preceding156 E1
branches independently audited as240/240 against the frozen manifest, artifact
hashes, frame mappings and recomputed RGB scores. Each task has two development
episodes ×three paired sampling seeds ×seven conditions. No physical GT or
material-point accuracy is claimed for these real mini episodes.

## Matched comparison

All conditions predict source frames32–95 from the same generated prefix0–31.
After predicting and scoring frame t, the observed image at t is encoded into
history. Masks cover frames `[32,32+L)` with L=4/9/18. The reference is the same
observation-injection procedure with clean images. Native open-loop rollout is
a separate protocol, not the denominator for this occlusion effect.

Rectangles and127-gray fill were fixed before intervention outputs. Object and
background rectangles have equal area within each task. The object ROI is fixed
from initial imagery; it is not a per-frame GT object mask or material identity
label, and full-object coverage is not certified.

| Task | Condition | Whole-frame MSE | Fixed object ROI MSE |
|---|---|---|---|
| PushT | Clean injection | 0.0005268 | 0.0005183 |
| PushT | Object mask L4 | 0.0006503 | 0.0014748 |
| PushT | Object mask L9 | 0.0008816 | 0.0032307 |
| PushT | Object mask L18 | 0.0013034 | 0.0062733 |
| PushT | Background mask L18 | 0.0010966 | 0.0005334 |
| Rope | Clean injection | 0.0005338 | 0.0008875 |
| Rope | Object mask L4 | 0.0006013 | 0.0012669 |
| Rope | Object mask L9 | 0.0009487 | 0.0031733 |
| Rope | Object mask L18 | 0.0015481 | 0.0064351 |
| Rope | Background mask L18 | 0.0005357 | 0.0008952 |

These are source-macro values after averaging seeds. All14 task/condition cells
and denominators are in [E2_SUMMARY.csv](E2_SUMMARY.csv).
Longer exposure changes the number of affected frames, so whole-window MSE alone
cannot identify a memory horizon. [E2_ANALYSIS.json](E2_ANALYSIS.json) additionally
reports the first unmasked frame **before its observation is injected**, paired
against clean injection at the exact same source timestamp and ROI.

Object-region corruption increases fixed-ROI prediction error in this subset.
For PushT, background corruption also increases whole-frame error while leaving
the object ROI near its clean value. This illustrates why scene-wide video error
cannot be treated as object-state error. These are input-sensitivity diagnostics;
pretrained OOD masks and observation replacement remain alternative explanations.
Two sources per task do not establish a general rigid/deformable difference.

## Protocol checks

- All84 first predictions at frame32 are exactly equal across the seven
  conditions within each of12 source/seed groups. Current-frame corrupted
  observations have not leaked into their own prediction.
- Two actual16-step native replays per task, with and without output-only
  corruption, have latent maximum difference0 while the displayed RGB changes.
- Replacing all nine differing history slots by identical observation encodings
  yields identical subsequent outputs. Before replacement, output differences
  were0.53785 for PushT and0.43664 for Rope; after replacement both are0.
  This is an information-erasure property of the protocol, not a forgetting result.
- The physical-state benchmark therefore uses native latent propagation and
  separately trained occlusion distributions; it does not infer memory failure
  from repeated forced replacement by identical masked RGB.

Local evidence: `results/world_memory/pretrained_formal_v1/full_audit/report.json`,
per-run raw predictions/RGB/metrics/videos and `results/world_memory/e2_protocols/`.
All sampling seeds are0/1/2; physical-state probing and future-access protocols
remain separate from these observation-level scores.
