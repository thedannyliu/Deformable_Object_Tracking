# Released verifier on a custom four-tracker pool

Official verifier checkpoint with complete strict tensor validation. CNN features require no DINOv3. Cached teachers: TAPNext++, DINOv2 Track-On2, CoTracker3 online, AllTracker. This is an offline full-sequence selector; majority visibility is separate from the selected coordinate. It is not the official six-teacher leaderboard or Track-On-R student. No GT is used by inference.

| Dataset | Model | Held-out groups | PCK4 | Correct+visible4 |
|---|---|---:|---:|---:|
| DOT | alltracker | 20 | 100.0% | 100.0% |
| DOT | cotracker3_online | 20 | 100.0% | 100.0% |
| DOT | tapnextpp | 20 | 100.0% | 100.0% |
| DOT | trackon2 | 20 | 99.7% | 99.5% |
| DOT | verifier_custom4 | 20 | 100.0% | 100.0% |
| RoboTAP | alltracker | 29 | 94.0% | 93.0% |
| RoboTAP | cotracker3_online | 29 | 92.9% | 91.2% |
| RoboTAP | tapnextpp | 29 | 86.9% | 86.1% |
| RoboTAP | trackon2 | 29 | 88.2% | 86.2% |
| RoboTAP | verifier_custom4 | 29 | 95.2% | 92.5% |
| VR-Folding-rendered-material-ray-v2 | alltracker | 8 | 64.3% | 56.3% |
| VR-Folding-rendered-material-ray-v2 | cotracker3_online | 8 | 65.5% | 63.8% |
| VR-Folding-rendered-material-ray-v2 | tapnextpp | 8 | 65.5% | 55.2% |
| VR-Folding-rendered-material-ray-v2 | trackon2 | 8 | 64.2% | 51.9% |
| VR-Folding-rendered-material-ray-v2 | verifier_custom4 | 8 | 69.2% | 55.9% |

Descriptive source bootstrap and paired effects are in the JSON artifacts. VR eight assets remains exploratory. Teacher inference cost must be added to verifier cost; cached-teacher inference is not free at deployment. FP32 reference attention is not a compiled-kernel throughput claim.

[Overlay review](../../../results/public_gt_20261013/verifier_custom4/review/review.html).
