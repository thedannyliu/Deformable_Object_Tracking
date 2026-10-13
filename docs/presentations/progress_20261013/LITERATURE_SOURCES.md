# Primary sources for the progress deck

Slide 18 positions the proposal relative to existing work. These are literature
mechanisms, not experiments executed in this project. The proposal on slide 19
has not been implemented or shown to outperform them.

Subsequent memory-focused review: [Memory tracking survey](../../../reference/MEMORY_TRACKING_SURVEY_zh_TW.md)
and [source ledger](../../literature/2026-10-13-memory-survey/SOURCES.md).
These extend the literature notes; they do not add new experiments to the deck.

| Work | What the deck attributes to it | Scope / limitation |
|---|---|---|
| [TAPTRv3](https://arxiv.org/html/2411.18671) | Initial query content anchor and visibility-weighted historical information | Its scene-cut global matching should not be described as a general trigger for every tracking failure. An anchor is not a physical material-identity guarantee. |
| [MFTIQ](https://openaccess.thecvf.com/content/WACV2025/html/Serych_MFTIQ_Multi-Flow_Tracker_with_Independent_Matching_Quality_Estimation_WACV_2025_paper.html) | Flow-chain candidates and independent matching-quality estimation | Original/current image matching quality does not certify cloth material identity. |
| [GenPT](https://arxiv.org/html/2510.20951v1) and [official code](https://github.com/tesfaldet/genpt) | Flow-matching distributions over multiple trajectories; confidence-based and GT-oracle candidate selection differ | Generative point tracking is prior work. Adding flow matching alone is not our novelty. |
| [ReTracker](https://www.openaccess.thecvf.com/content/ICCV2025/papers/Tan_ReTracker_Exploring_Image_Matching_for_Robust_Online_Any_Point_Tracking_ICCV_2025_paper.pdf) | Initial/current global matching, history and local refinement | No successful ReTracker inference is included in this deck; it is related work, not a measured baseline here. |
| [GarmentTracking](https://arxiv.org/abs/2303.13913) | Canonical garment correspondence / NOCS information | Point-cloud garment setting and initialization assumptions differ from arbitrary RGB tracking. |
| [OmniMotion](https://openaccess.thecvf.com/content/ICCV2023/html/Wang_Tracking_Everything_Everywhere_All_at_Once_ICCV_2023_paper.html) | Shared canonical representation and invertible mappings | Consistent mappings may still be physically wrong; test-time optimization differs from causal tracking. |
| [TAPNext++](https://arxiv.org/html/2604.10582v1) | Re-detection-specific evaluation, used in the project's public-GT scoring | AJ_RD alone does not certify material identity when projected points are close. |
| [Track-On official implementations](https://github.com/gorkaydemir/track_on) | Online memory / re-ranking; learned verifier and distilled tracker are different deployment modes | Our Custom4 verifier is offline and uses a custom four-teacher pool. Track-On-R is a single trained tracker. |
| [Flow Matching for Generative Modeling](https://arxiv.org/abs/2210.02747) | Conditional generative modeling as a possible representation tool | The final slide is a proposal; this is not optical flow. |

The material-neighborhood representation, identity-conditioned multimodal
correspondence, and calibrated accept-or-retain mechanism are hypotheses.
They require fixed-pool comparisons, uncertainty controls, identity-capable GT,
coverage–risk measurement, and real-world transfer tests before contribution
claims are justified.
