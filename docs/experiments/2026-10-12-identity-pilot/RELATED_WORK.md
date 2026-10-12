# Closest-work check — 2026-10-12

Primary-source review for the diagnostic pilot; not an exhaustive novelty review.

| Source | Existing mechanism | Implication for this project |
|---|---|---|
| [Chi & Berenson, Occlusion-robust Deformable Object Tracking without Physics Simulation](https://arxiv.org/abs/2101.00733) | CPD, locally linear embedding/topological consistency, RGB-D free-space reasoning and previous-shape retrieval for severe occlusion | Topology plus historical-state recovery is prior work. Any future claim must isolate a new material-identity mechanism and compare against appropriate controls. |
| [TrackDeform3D official project](https://roahmlab.github.io/trackDeform3D-core-tracking/) | Initializes keypoints/topology from foreground RGB-D point clouds and tracks a structured graph | Different inputs and structural assumptions from RGB general trackers. Material identity needs independent reference; geometric consistency is not an interchangeable endpoint. |
| [CoWTracker official implementation](https://github.com/facebookresearch/cowtracker) | Dense 2D tracking by warping, with a video transformer; authors describe occlusion/rapid-motion robustness | A relevant later general-tracker check, not an additional week-two baseline. Generic occlusion robustness does not settle same-material recovery on this pilot. |

The current contribution is an auditable diagnostic workflow and hypothesis test,
not a new tracking algorithm. If oracle requery shows headroom, the next review
must cover query-template memory, long-term point reidentification, confidence
calibration and deformable correspondence before proposing a novelty claim.
