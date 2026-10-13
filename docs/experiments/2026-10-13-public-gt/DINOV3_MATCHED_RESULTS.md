# Matched DINOv3 Track-On2 and Track-On-R

Released models use the same pinned ViT-S+ backbone, native config/query budget and reference attention. No GT after initial query, no quantization or training. R-vs-DINOv3-2 compares different released task-training checkpoints; older DINOv2-vs-DINOv3 systems also differ in training, so that comparison is not an encoder-only ablation.

| Dataset | Model | Held-out sources | PCK4 | Correct+visible4 |
|---|---|---:|---:|---:|
| DOT | alltracker | 20 | 100.0% | 100.0% |
| DOT | cotracker3_online | 20 | 100.0% | 100.0% |
| DOT | tapnextpp | 20 | 100.0% | 100.0% |
| DOT | trackon2 | 20 | 99.7% | 99.5% |
| DOT | trackon2_dinov3 | 20 | 99.8% | 99.8% |
| DOT | trackonr | 20 | 100.0% | 99.9% |
| RoboTAP | alltracker | 29 | 94.0% | 93.0% |
| RoboTAP | cotracker3_online | 29 | 92.9% | 91.2% |
| RoboTAP | tapnextpp | 29 | 86.9% | 86.1% |
| RoboTAP | trackon2 | 29 | 88.2% | 86.2% |
| RoboTAP | trackon2_dinov3 | 29 | 87.3% | 85.5% |
| RoboTAP | trackonr | 29 | 92.7% | 91.9% |
| VR-Folding-rendered-material-ray-v2 | alltracker | 8 | 64.3% | 56.3% |
| VR-Folding-rendered-material-ray-v2 | cotracker3_online | 8 | 65.5% | 63.8% |
| VR-Folding-rendered-material-ray-v2 | tapnextpp | 8 | 65.5% | 55.2% |
| VR-Folding-rendered-material-ray-v2 | trackon2 | 8 | 64.2% | 51.9% |
| VR-Folding-rendered-material-ray-v2 | trackon2_dinov3 | 8 | 62.3% | 52.0% |
| VR-Folding-rendered-material-ray-v2 | trackonr | 8 | 66.2% | 60.8% |

Counts frozen from development runtime, not outcomes. Source-matched95% paired descriptive intervals in matched_effects; no primary-family confirmatory claim. The six human clips remain development, sparse/dense references separated. Temporal access remains causal memory72 for the two new models.

[Overlay review](../../../results/public_gt_20261013/dinov3_matching/review/review.html). [Six-clip measured results](dinov3_six_clip_evaluation.json).
