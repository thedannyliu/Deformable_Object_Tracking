# Memory tracking survey — source ledger

Checked on 2026-10-13. Main document:
[Memory、遮擋恢復與材料點身分](../../../reference/MEMORY_TRACKING_SURVEY_zh_TW.md).
This is a bounded thematic review, not an exhaustive systematic review. Paper
claims, local code facts, and experimental proposals are kept separate. Scores
in the survey are author-reported, not reproduced results from this project.

## Primary sources and extraction locations

Version suffixes below identify the text actually consulted. They do not assert
that a historical version is the newest release. In particular, the SAM2/SAM3
cards concern the specified original papers, not every subsequent API release.
Track-On2 v2 was checked after v1: component tables moved from IV/V to V/VI and
v2 adds inference memory-update comparisons in Table VIII.

| ID | Work / consulted source | Extracted locations | Verification boundary |
|---|---|---|---|
| P01 | Qu et al., *TAPTRv3: Spatial and Temporal Context Foster Robust Tracking of Any Point in Long Video*, [2411.18671v2](https://arxiv.org/html/2411.18671v2) | §§3.1–3.4; §4.2; Tables 2, 4 | Initial content/context, visibility-weighted history, scene-cut trigger; simplified ablation setting recorded |
| P02 | *Track-On2: Enhancing Online Point Tracking with Memory*, [2509.19115v2](https://arxiv.org/html/2509.19115v2) | §§III, IV-E3–7, IV-F; Tables V, VI, VIII | Causal memory/re-ranking; fixed-capacity update schedules; texture failure cases; not an encoder-only intervention |
| P03 | Dong & Fu, *Online Dense Point Tracking with Streaming Memory* (SPOT), [2503.06471v2](https://arxiv.org/html/2503.06471v2) | §§3.2–3.4, 4.4; Tables 3, 4 | Initial features splatted into current coordinates; visibility mask; explicit long-occlusion/pairwise limitation |
| P04 | Tan et al., *ReTracker: Exploring Image Matching for Robust Online Any Point Tracking*, [ICCV 2025 paper](https://openaccess.thecvf.com/content/ICCV2025/papers/Tan_ReTracker_Exploring_Image_Matching_for_Robust_Online_Any_Point_Tracking_ICCV_2025_paper.pdf) | Main Table 3; [supplement](https://openaccess.thecvf.com/content/ICCV2025/supplemental/Tan_ReTracker_Exploring_Image_ICCV_2025_supplemental.pdf) §§1.4–1.5 | Low local confidence triggers next-frame global search; high-confidence historical patches; local checkpoint inference not completed |
| P05 | Serych, Neoral & Matas, *MFTIQ: Multi-Flow Tracker with Independent Matching Quality Estimation*, [2411.09551v1](https://arxiv.org/html/2411.09551v1) | §§3.1–3.2, 4.1 | Original/current/candidate quality assessment; flow-chain selection, not a persistent material posterior |
| P06 | *TAPNext++: What's Next for Tracking Any Point (TAP)?*, [2604.10582v1](https://arxiv.org/html/2604.10582v1) | §3; §4.1; Table 3 | Training/roll/occluded supervision and exact AJ_RD event eligibility; not precise recovery latency |
| P07 | *Generative Point Tracking with Flow Matching* (GenPT), [2510.20951v1](https://arxiv.org/html/2510.20951v1) | §5.2; Tables 1–2 | Window trajectory samples; confidence versus GT best-of-N; oracle is privileged |
| P08 | *Real-World Point Tracking with Verifier-Guided Pseudo-Labeling*, [2603.12217v1](https://arxiv.org/html/2603.12217v1) | §§4.1–4.5 | Unmasked temporal verifier versus causal fine-tuned Track-On-R; official six-teacher pool differs from local Custom4 |
| O01 | Ravi et al., *SAM 2: Segment Anything in Images and Videos*, [2408.00714v1](https://arxiv.org/html/2408.00714v1) | §4; §8.2.3 Table 12 | Prompt/recent spatial memory and object pointers; first-frame VOS versus interactive prompts |
| O02 | *SAM 3: Segment Anything with Concepts*, [2511.16719v1](https://arxiv.org/html/2511.16719v1) | §3, video detector/tracker paragraph | Concept-video presence selection and periodic detector-mask re-prompt; not verified for every visual-prompt API |
| O03 | Cheng & Schwing, *XMem: Long-Term Video Object Segmentation with an Atkinson-Shiffrin Memory Model*, [ECCV 2022 paper](https://www.ecva.net/papers/eccv_2022/papers_ECCV/papers/136880633.pdf) | §§3.1–3.5, 4.4 | Sensory/working/long-term consolidation; motion/blur limitation; no cloth identity guarantee |
| O04 | Cheng et al., *Putting the Object Back into Video Object Segmentation* (Cutie), [2310.12982v2](https://arxiv.org/html/2310.12982v2) | §§3.1–3.3, 4.2; Tables 4–6 | Pixel/object interaction, foreground/background reading; ± values are training-seed standard deviations |
| O05 | *SAMURAI: Adapting Segment Anything Model for Zero-Shot Visual Tracking with Motion-Aware Memory*, [2411.11922v1](https://arxiv.org/html/2411.11922v1) | §§4.1–4.2, 5.3; Table 3 | Mask/occurrence/Kalman thresholds; LaSOT ablation; box motion is not per-material motion |
| O06 | Ding et al., *SAM2Long: Enhancing SAM 2 for Long Video Segmentation with a Training-Free Memory Tree*, [2410.16268v3](https://arxiv.org/html/2410.16268v3) | §§3.2–3.3, 4.4; Table 6 | Separate hypothesis banks; online tree expansion versus final-path readout distinguished; RTX3090 timing |
| O07 | Videnovic, Lukezic & Kristan, *A Distractor-Aware Memory for Visual Object Tracking with SAM2*, [CVPR 2025 paper](https://openaccess.thecvf.com/content/CVPR2025/papers/Videnovic_A_Distractor-Aware_Memory_for_Visual_Object_Tracking_with_SAM2_CVPR_2025_paper.pdf) | §§3.2, 5.1; Table 1 | RAM/DRM, presence and stable distractor admission; 180 DiDi sources; published name DAM4SAM replaces v1's SAM2.1++ |
| O08 | Alansari et al., *Rethinking Memory Design in SAM-Based Visual Object Tracking*, [2512.22624v1](https://arxiv.org/html/2512.22624v1) | §§3.2–3.3; Tables 1–3; abstract caveat | Partial hybrid tables have missing entries; no complete ranking inferred from abstract |
| C01 | Xue et al., *GarmentTracking: Category-Level Garment Pose Tracking*, [2303.13913v2](https://arxiv.org/html/2303.13913v2) | §§4.1.3, 5.2, 5.3.2 | Point-cloud canonical initialization, NOCS symmetry ablation, correspondence versus Chamfer metrics |
| C02 | Wang et al., *Tracking Everything Everywhere All at Once* (OmniMotion), [2306.05422v2](https://arxiv.org/html/2306.05422v2) | §§3–5 | Quasi-3D canonical index, bijections, full-video optimization; cycle consistency does not establish physical truth |
| S01 | Anand et al., *QueST: Persistent Queries as Semantic Monitors for Drift Suppression in Long-Horizon Tracking*, [2605.09513v1](https://arxiv.org/html/2605.09513v1) | §§2–3; CAO Workshop at ICLR 2026 source header | Supplementary scope: semantic entities/depth/kinematics differ from arbitrary material queries; temporal-access descriptions need implementation audit |

O07 has a later expanded work, [Distractor-Aware Memory-Based Visual Object
Tracking](https://arxiv.org/abs/2509.13864). Its bibliographic record and official
repository were checked; this survey's detailed algorithm and DiDi numbers are
from the CVPR paper, not silently substituted from the expanded version.

## Official code / project entrypoints

These are reading and potential reproduction entrypoints. Inclusion does not
mean we installed, audited every backend, obtained a checkpoint, or reproduced
the paper. Pin code/config/checkpoint commits before an experiment.

- [TAPTR project](https://taptr.github.io/) — listed in the paper.
- [Track-On](https://github.com/gorkaydemir/track_on) — memory trackers.
- [Local Track-On-R code](../../../external/track_on_r/model/trackon_predictor.py) — the executable implementation previously used in this project.
- [SPOT](https://github.com/DQiaole/SPOT) — official dense streaming implementation.
- [ReTracker](https://github.com/re-tracker/ReTracker) — matches local external/ReTracker README.
- [GenPT](https://github.com/tesfaldet/genpt) — generative tracker.
- [SAM2](https://github.com/facebookresearch/sam2), [SAM3](https://github.com/facebookresearch/sam3) — record exact prompting API and mode.
- [XMem](https://github.com/hkchengrex/XMem), [Cutie](https://github.com/hkchengrex/Cutie).
- [SAMURAI](https://github.com/yangchris11/samurai), [SAM2Long](https://github.com/Mark12Ding/SAM2Long).
- [DAM4SAM](https://github.com/EndoTracer/DAM4SAMpublic) — official current entrypoint; older author URL also appears in the paper.
- [SAM3-TrackBench](https://github.com/HamadYA/SAM3-TrackBench) — paper's SAM3_Tracking_Zoo URL redirects here; current main and legacy v1 wrapper differ.
- [GarmentTracking](https://github.com/xiaoxiaoxh/GarmentTracking).
- [QueST](https://github.com/AnandMayank/QueST) — listed in original paper; no local audit.

## Local source facts and retrieval verification

The prior local code audit is detailed in
[MEMORY_AND_OBJECT_TRACKING](../../../reference/MEMORY_AND_OBJECT_TRACKING_zh_TW.md).
Hashes below identify the files read. They do not prove a hypothesis about memory
contamination or imply that the newer paper's optional schedules ran locally.

| Local file | SHA256 |
|---|---|
| external/track_on_r/model/trackon.py | `1f24df41612139b63c93fe24999b8efff981eaa99fcce276fe4a9d83040ce268` |
| external/track_on_r/model/trackon_predictor.py | `7630a7a0f41f1bf33735959eaee8d22863e2b31c3e85488c0e0252aeec02e277` |
| external/track_on_r/config/test.yaml | `5068b3a9a3c1d88bf2533d440664c4a860396fcbe9a8be6a05e8735033cfebbe` |

Some CVF PDF opens failed in the browser tool. Direct HTTPS retrieval succeeded
with HTTP 200 and `pdftotext -layout` exit 0 for these exact documents. PDFs and
full extracted text remain in the ignored local runbook, not in Git.

| Document | PDF SHA256 |
|---|---|
| ReTracker ICCV main | `97a46e5967acd857796e78b361c357fffc1b118dbd1118bc3996c7adc911c009` |
| ReTracker ICCV supplement | `a2ae60d197aa54d0e94910e190964317026f034eca65c90df77197e0e4c41a0a` |
| DAM4SAM CVPR main | `48a7d8a00ce7f0b6c441541653d70d1839a7d4f39ddefb04c78c1b0fd9a62fc2` |

An initially guessed OmniMotion identifier resolved to an unrelated astronomy
paper and was excluded. The verified identifier is **2306.05422**. Searches and
retrieval failures are preserved in the local stream; only verified primary
sources support the survey.

## Review procedure attribution

The scientific-critical-thinking skill materially informed evidence extraction,
scope separation and the distinction between author results and our hypotheses.
Its requested software/procedure reference was verified at the current arXiv
record (v2 as of this review; no journal reference listed): Kassis, T., Agarwal,
V., He, Y., Patel, D., & Brueckner, A. M. (2026), [Scientific Agent Skills: A
Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065).
This is attribution for the review workflow, not evidence that any tracking
design works.
