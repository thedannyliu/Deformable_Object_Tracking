# Weekly Progress — Speaker Notes

Historical V1 section: slides1–26. Verified updates follow; final two pages remain reserved.

## Slide01: Tracking Under Occlusion

This week connects two parts of the project. We first revisit the six manually annotated videos and compare all completed tracking settings under the same sparse reference. We then move from tracking observed pixels to predicting physical state with IWS. The central question is whether information about the same physical object survives temporary loss of visibility. The current results contain useful engineering checks and negative diagnostics, but they do not establish a general memory-capacity limitation. I will distinguish the released pretrained models from our separately trained simulation models throughout. New pretrained adaptation and natural-occlusion experiments are intentionally excluded from this version because they are still being validated.

Sources:
- docs/presentations/weekly_20261027/SOURCES.json
- docs/experiments/2026-10-27-world-memory/REDESIGN_AND_VALID_CLAIMS_zh_TW.md

## Slide02: Six videos, twelve primary settings

These are all twelve primary settings, without sorting them into an overall leaderboard. Each cell is PCK at a strict four-pixel threshold after scaling each coordinate axis to a 256 by 256 grid. The six-video macro gives each video equal weight. It is not a pooled average over all annotations, because the shirt has many more labels than the other clips. Chat uses sparse batches and can see later target images within a batch. Some trackers are strictly causal, others use windows or full-sequence future information. These differences are part of the experiment conditions. The labels are single-annotator sparse 2D development references, so this table cannot support a general SOTA or deformability-causality claim.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.json
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.csv

## Slide03: Sampling, support, and incomplete settings

This page completes the inventory. TAPTRv3, SPOT and MFTIQ were also run on the same sparse image schedule used for Chat. Matching sampled images does not remove Chat batch lookahead or make the architectures equal-compute. Progressive TAPIP3D and the two support-point controls remain separate configurations. The support controls add sixty-four queries, so they are not pure replacements under an equal query budget. The historical CoTracker3 offline run covers only one clip and receives no six-video macro. ReTracker is unavailable because checkpoint retrieval failed; N/A is not zero accuracy. Keeping these rows prevents missing and unsuccessful execution states from disappearing from the weekly report.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.json

## Slide04: Chat UI GPT 6 high

The three videos on this page are the same Paper, Shirt and Tray scenes used on every model page. They are generated from saved predictions and unchanged human labels; no model is rerun for this presentation. Only actually annotated frames and initialization frames appear, at two frames per second for inspection. That playback rate is not physical time. Green rings mark the human reference, pink crosses mark predictions classified visible, and gray crosses retain hidden predictions so that errors are not visually suppressed. The model name is the user-reported Chat UI label, not a verified API identity. Inputs contain up to six target images per batch and allow within-batch future access. Its strong tray and cube scores do not make it a causal frame-by-frame tracker. The six-video macro is descriptive. Wiping remains a shared failure case and is shown separately rather than omitted from the scores.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.json
- docs/experiments/2026-10-26-chat-tracking/TEMPORAL_ACCESS_zh_TW.md

## Slide05: TAPTRv3 R18

The three videos on this page are the same Paper, Shirt and Tray scenes used on every model page. They are generated from saved predictions and unchanged human labels; no model is rerun for this presentation. Only actually annotated frames and initialization frames appear, at two frames per second for inspection. That playback rate is not physical time. Green rings mark the human reference, pink crosses mark predictions classified visible, and gray crosses retain hidden predictions so that errors are not visually suppressed. TAPTRv3 has the highest six-video macro among the tested native causal settings. We used the released R18 streaming path and a PyTorch MSDA reference; global matching is still marked TODO upstream. This is not a universal long-memory benchmark. The six-video macro is descriptive. Wiping remains a shared failure case and is shown separately rather than omitted from the scores.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.json
- docs/experiments/2026-10-26-chat-tracking/TEMPORAL_ACCESS_zh_TW.md

## Slide06: Track-On-R

The three videos on this page are the same Paper, Shirt and Tray scenes used on every model page. They are generated from saved predictions and unchanged human labels; no model is rerun for this presentation. Only actually annotated frames and initialization frames appear, at two frames per second for inspection. That playback rate is not physical time. Green rings mark the human reference, pink crosses mark predictions classified visible, and gray crosses retain hidden predictions so that errors are not visually suppressed. Track-On-R is a strong general causal baseline in this audit. The examples help separate an improvement in some observed-image tracks from an explanation of persistent hidden state. We have not isolated its memory mechanism in a same-backbone causal ablation. The six-video macro is descriptive. Wiping remains a shared failure case and is shown separately rather than omitted from the scores.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.json
- docs/experiments/2026-10-26-chat-tracking/TEMPORAL_ACCESS_zh_TW.md

## Slide07: TAPNext++

The three videos on this page are the same Paper, Shirt and Tray scenes used on every model page. They are generated from saved predictions and unchanged human labels; no model is rerun for this presentation. Only actually annotated frames and initialization frames appear, at two frames per second for inspection. That playback rate is not physical time. Green rings mark the human reference, pink crosses mark predictions classified visible, and gray crosses retain hidden predictions so that errors are not visually suppressed. TAPNext++ provides another general causal reference. Its shirt and rigid-object behavior differs across clips. The point of this page is to inspect where predictions follow the original material location, remain on the background, or attach to another visually plausible region. The six-video macro is descriptive. Wiping remains a shared failure case and is shown separately rather than omitted from the scores.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.json
- docs/experiments/2026-10-26-chat-tracking/TEMPORAL_ACCESS_zh_TW.md

## Slide08: BootsTAPIR

The three videos on this page are the same Paper, Shirt and Tray scenes used on every model page. They are generated from saved predictions and unchanged human labels; no model is rerun for this presentation. Only actually annotated frames and initialization frames appear, at two frames per second for inspection. That playback rate is not physical time. Green rings mark the human reference, pink crosses mark predictions classified visible, and gray crosses retain hidden predictions so that errors are not visually suppressed. BootsTAPIR is an offline baseline and can use future RGB. Its scores must therefore be read under a different information budget from strictly causal models. We retain that advantage explicitly instead of calling the table an equal-input ranking. The six-video macro is descriptive. Wiping remains a shared failure case and is shown separately rather than omitted from the scores.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.json
- docs/experiments/2026-10-26-chat-tracking/TEMPORAL_ACCESS_zh_TW.md

## Slide09: Wiping remains a shared failure case

On the wiping clip, all primary settings remain near the floor on the current sparse reference. The strongest primary values are still only a few percent at this threshold. This matters because a model that looks good on several rigid clips can still fail badly when the original cloth point becomes difficult to identify. But the observation alone does not identify a memory mechanism. The object, motion, visibility, camera and annotation density differ across videos. We also cannot infer precise recovery latency from sparse labels. The next question is therefore not simply which tracker has the largest score, but how to build controlled situations where past information is necessary and can be intervened on.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.json

## Slide10: What does IWS predict?

IWS first compresses RGB with an encoder. The dynamics model uses a short ordered latent history and action conditioning to produce a new latent, which is fed back into the sliding history for subsequent predictions. A decoder generates the displayed RGB. In the audited configuration the effective history contains nine slots. This window does not automatically imply a nine-frame memory limit because generated latents could carry information forward. Conversely, an image that looks plausible does not establish correct physical state. The released model has no built-in output for our eight material points. We train separate probes or state heads to evaluate those quantities. The diagram describes the model family; checkpoint provenance and experimental information access are specified on the next pages.

Sources:
- docs/experiments/2026-10-27-world-memory/PLAN_zh_TW.md
- scripts/world_memory/forecast.py

## Slide11: Released IWS in its original domain

These are the full released pretrained models in their original real-robot domains, taken from already audited E1a caches. The examples were fixed to episode zero, sampling seed zero and history nine rather than chosen as the best-looking outputs. Only actual frame zero initializes the rollout; frames one through thirty-one are already generated before the displayed segment begins. The conditioning follows recorded robot forward kinematics at image timestamps, not a policy newly deployed in a closed loop. The generated scenes retain recognizable real-world appearance, but there are still location and shape differences. These examples are different from our simulation checkpoints and cannot be directly ranked against them because domains, controls and initialization information differ.

Sources:
- docs/experiments/2026-10-27-world-memory/PRETRAINED_BASELINES_zh_TW.md
- docs/experiments/2026-10-27-world-memory/media/pretrained_examples_v1/manifest.json

## Slide12: Two domains, two distinct evidence paths

The experiment ladder separates engineering validity, readable state information, causal use of history and added memory mechanisms. E0 to E2 use complete released weights on official data. E3 onward introduced a controlled simulator to obtain exact material identities and physical coordinates, with a shared adapted autoencoder and separately initialized dynamics. Those simulation dynamics were trained from scratch for three thousand updates. The label native on those videos means no extra E6 residual memory; it does not mean the released checkpoint. Our initial gates checked physics stability and codec reconstruction but were insufficient for clean long-horizon dynamics. The failure of both simulation baselines limits memory-specific interpretations of E4 to E6.

Sources:
- docs/experiments/2026-10-27-world-memory/EXPERIMENTS_zh_TW.md
- docs/experiments/2026-10-27-world-memory/RESEARCH_VALIDITY_REVIEW_zh_TW.md

## Slide13: More context improves released-model prediction

We varied the effective context length across one, two, five and nine slots while using the released checkpoints and paired sampling seeds. The average RGB error decreases with more context on both tasks. For PushT the one-slot mean is about 0.01146 and the nine-slot mean about 0.00248; for Rope the corresponding values are about 0.00989 and 0.00320. Five physical source episodes per task are the independent development units; repeated sampling seeds do not multiply that sample size. Truncation also shortens action history, so this is a joint temporal-context intervention. It does not establish that hidden physical state is correct, that deformable objects require more capacity, or that a model trained for shorter context would behave the same way.

Sources:
- docs/experiments/2026-10-27-world-memory/E1_SUMMARY.csv
- docs/experiments/2026-10-27-world-memory/E1_ANALYSIS.json
- docs/experiments/2026-10-27-world-memory/E1_RESULTS.md

## Slide14: Masking outputs is different from changing history

A gray rectangle can correspond to different experiments. P0 changes only the displayed image and cannot directly alter the latent trajectory; that invariance was checked. P1 first saves a prediction and then inserts an actual observation, possibly masked, into history. P2 is a native open-loop forecast conditioned on a scheduled mask bit and receives no new actual RGB after the prefix. The E2 campaign used eighty-four observation-injection branches on official data; together with E1 the two-hundred-forty-branch audit checked artifacts and protocol alignment. These operations must not be pooled into a claim about natural occlusion. In particular, if every history slot is replaced by the same masked observation, later identical inputs are imposed by the interface, not a discovery that a recurrent generated state forgot.

Sources:
- docs/experiments/2026-10-27-world-memory/E2_RESULTS.md
- docs/experiments/2026-10-27-world-memory/E2_ANALYSIS.json
- docs/experiments/2026-10-27-world-memory/REDESIGN_AND_VALID_CLAIMS_zh_TW.md

## Slide15: State readout did not beat simple controls

We trained small readouts on frozen generated states and compared them with controls selected using validation data only. The primary contrast is normalized clipped three-dimensional endpoint error for the ordered latent-bank probe minus the selected control during L18 masking. The rigid difference is approximately plus 0.424 and the rope difference plus 0.198, with source-level intervals entirely above zero. Each kind has one hundred independent test sources; the three training seeds are first averaged within each source. The family contains two primary tests and uses Holm adjustment. Independent numeric readback has completed. This is negative evidence for the current checkpoints, pooling, readout family and budget. It neither proves that all latent information is absent nor identifies memory capacity as the cause.

Sources:
- docs/experiments/2026-10-27-world-memory/H1_AUDITED_RESULTS.json
- docs/experiments/2026-10-27-world-memory/H1_AUDITED_RESULTS_zh_TW.md

## Slide16: No semantic rescue from history interventions

The existing counterfactual cohort contains forty paired rigid worlds and forty paired rope worlds with different initial physical states, matched masked observations and subsequent actions. We tested older-slot swaps, full swaps, sham operations, round trips and insertion of a previously observed anchor. The displayed values are descriptive normalized clipped state errors at frames seventy-two through ninety-five, averaged across the same physical pairs and training seeds. Correct and wrong anchors have almost identical results here. The intervention implementation was checked, including exact sham and full-swap invariants, but that does not turn these negative outputs into a universal causal conclusion. The baseline is already inaccurate and the anchor is inserted only once. This is not the proposed cloth left-over-right versus right-over-left experiment.

Sources:
- docs/experiments/2026-10-27-world-memory/E5_ROPE_INTERIM.json
- docs/experiments/2026-10-27-world-memory/E5_RIGID_INTERIM.json
- docs/experiments/2026-10-27-world-memory/H1_AUDITED_RESULTS.json

## Slide17: Rope: separate reconstruction from forecasting

This fixed validation source diagnoses where visible failure begins. From left to right the panels show the actual simulator reference, current-image autoencoder reconstruction, one-step prediction using the actual previous nine images, and an open-loop rollout initialized from the real prefix. AE sees the current image and one-step repeatedly sees actual post-prefix history, so both are privileged diagnostic controls, not competing memory methods. The first one-step and open-loop latent are required to match exactly, with the same action and random streams. Reconstruction already has some tool-color and detail errors, one-step prediction is also imperfect, and repeated self-generated history is substantially worse. Across the complete twenty-four-case diagnostic, all saved per-frame metrics and video frame counts were independently checked. The evidence supports fixing general dynamics and closed-loop distribution problems first; it does not isolate a unique memory failure.

Sources:
- docs/experiments/2026-10-27-world-memory/FOUNDATION_RESULTS.json
- docs/experiments/2026-10-27-world-memory/FOUNDATION_RESULTS_zh_TW.md

## Slide18: Rigid: separate reconstruction from forecasting

This fixed validation source diagnoses where visible failure begins. From left to right the panels show the actual simulator reference, current-image autoencoder reconstruction, one-step prediction using the actual previous nine images, and an open-loop rollout initialized from the real prefix. AE sees the current image and one-step repeatedly sees actual post-prefix history, so both are privileged diagnostic controls, not competing memory methods. The first one-step and open-loop latent are required to match exactly, with the same action and random streams. Reconstruction already has some tool-color and detail errors, one-step prediction is also imperfect, and repeated self-generated history is substantially worse. Across the complete twenty-four-case diagnostic, all saved per-frame metrics and video frame counts were independently checked. The evidence supports fixing general dynamics and closed-loop distribution problems first; it does not isolate a unique memory failure.

Sources:
- docs/experiments/2026-10-27-world-memory/FOUNDATION_RESULTS.json
- docs/experiments/2026-10-27-world-memory/FOUNDATION_RESULTS_zh_TW.md

## Slide19: What the evidence supports

The weekly conclusion is intentionally narrower than a claim that IWS lacks world memory. The released-model execution checks and the official-data history-length results remain valid. The current simulation probes fail to beat simple controls, and the counterfactual interventions did not provide reliable semantic rescue under the tested conditions. Those negative measurements are worth preserving. Their interpretation is limited by weak rope interaction, imperfect clean forecasts, the synthetic masking interface, short training clips and the chosen readouts. Eighteen matched memory modules have completed training, but full cohort evaluation and the complete proposed object-state memory are unfinished. We have not established a general deformable-versus-rigid memory effect, ruled out all distribution shift, or demonstrated a successful natural-occlusion method.

Sources:
- docs/experiments/2026-10-27-world-memory/REDESIGN_AND_VALID_CLAIMS_zh_TW.md
- docs/experiments/2026-10-27-world-memory/E6_TRAINING_COMPLETION.json

## Slide20: Next: natural occlusion and causal memory tests

The revised main experiment starts with a visible object, then an occlusion created by three-dimensional environment geometry, prediction while the object is hidden, and natural reappearance. Before any memory claim, the physical trajectory must contain nontrivial motion or deformation and the unoccluded baseline must be competent. Experiment A compares full, short, corrupted and persistently retained pre-occlusion information on the same scene, actions and random seed. Experiment B constructs matched cloth folds with the same current visible observations and later actions but distinct hidden material configurations, followed by memory swaps and semantic accuracy tests. Experiment C compares global recurrent and explicit point-state memories under matching labels, capacity and compute. Newly running adaptation and physical development jobs are not reported as completed results in this deck.

Sources:
- docs/experiments/2026-10-27-world-memory/REDESIGN_AND_VALID_CLAIMS_zh_TW.md

## Slide21: A1  Reference and metric definitions

The original six references are sparse, manually annotated two-dimensional development sources with fixed point identities. Query frames and ambiguous entries are excluded from scored denominators. PCK scales x and y separately to a two-hundred-fifty-six coordinate grid and uses a strict less-than threshold. Delta average is the arithmetic mean across five thresholds. Average Jaccard combines correct visible locations with false-positive penalties, while visibility accuracy and missing-coordinate rate are reported separately. A predicted-hidden point still receives position evaluation when GT is visible; missing coordinates are failures. There is no interpolation between human labels. These references do not validate metric 3D tracking or precise recovery latency.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS_zh_TW.md

## Slide22: A2  All complete settings: complementary metrics

This appendix retains complementary metrics for every complete setting. Position, visibility and missing coverage answer different questions. A system can have finite coordinates throughout and still drift badly, or classify visibility well without locating the original material point. The eighteen complete configurations include primary systems, sparse-schedule variants and support-query controls. Scores remain equal-weight six-video macros. No threshold is reselected for the presentation. The full per-clip numerators, denominators and unrounded values are available in the accompanying CSV and source reports. Missing or unavailable runs are handled on the earlier inventory page rather than assigned artificial zero scores.

Sources:
- docs/experiments/2026-10-27-long-memory/ALL_MODELS.json

## Slide23: A3  Temporal access is part of the condition

Temporal access is an experimental condition rather than a footnote to ignore when choosing a winner. Chat uses groups of sparse target images and may reason using a later target within the same batch. Native causal systems process every available frame without later RGB. CoTracker3 online and AllTracker use a sixteen-frame window with eight-frame steps, which permits window lookahead. Offline methods receive the full sequence. The chat-sparse tracker controls match which images are sampled, but do not give those trackers Chat batch lookahead or an explicit extra delta-time input. These differences prevent a controlled causal statement about model architecture or memory from the six-video score table alone.

Sources:
- docs/experiments/2026-10-26-chat-tracking/TEMPORAL_ACCESS_zh_TW.md
- docs/experiments/2026-10-27-long-memory/PROTOCOL_zh_TW.md

## Slide24: A4  IWS settings and reference access

The physical simulator uses fixed geometry and local surface coordinates to retain each point identity. GT coordinates and visibility are evaluator references or train-only supervision, not test-state initialization. The original simulation autoencoder was warmstarted from the released rope encoder and decoder and adapted for five hundred updates. Each dynamics model was initialized separately and trained for three thousand updates on ten-frame clips. Native evaluation uses a real prefix through frame thirty-one and then sixty-four generated steps; there is no real reappearance image injected when the mask bit turns off. The short clips, weak rope contact and imperfect clean rollout are substantial limitations. The new pretrained adaptation and natural geometry experiments are separate ongoing work.

Sources:
- docs/experiments/2026-10-27-world-memory/E3_SETUP.md
- docs/experiments/2026-10-27-world-memory/FOUNDATION_PROTOCOL_zh_TW.md
- docs/experiments/2026-10-27-world-memory/RESEARCH_VALIDITY_REVIEW_zh_TW.md

## Slide25: A5  Readout and intervention result scope

The H1 analysis selects the comparator using validation, averages the three training seeds within each physical test source and computes source-level paired uncertainty. The two primary contrasts use ten thousand bootstrap and sign-permutation draws with Holm adjustment across object kinds. Positive bank-minus-control differences are worse, not evidence of a successful probe. The independent readback verifies saved positions, visibility, RGB metrics, source and model hashes and intervention invariants. Some unsaved historical banks cannot be independently reconstructed. E5 uses forty repeated physical pairs per kind, not one hundred twenty independent examples from three training seeds. Its descriptive means do not establish the full H2 family or a general causal memory limitation.

Sources:
- docs/experiments/2026-10-27-world-memory/H1_AUDITED_RESULTS.json
- docs/experiments/2026-10-27-world-memory/H1_AUDITED_RESULTS_zh_TW.md

## Slide26: A6  Memory candidates: fits and measured cost

All eighteen registered feed-forward, global GRU and recurrent material-slot modules completed their prescribed training and checkpoint verification. This is not a complete-cohort accuracy result, and the current slots are not the full explicit position, velocity, feature and confidence design. All three candidates share train-only auxiliary state and visibility labels with similar parameter counts; the feed-forward control is necessary to separate recurrence from extra supervision. The timing table is an engineering measurement on one predetermined validation source per kind with three repeated fixed-noise timings on one H200 class. It excludes model and input loading and file writing, and native probes and memory heads have different CPU/GPU paths and prefix burn-in. Torch allocated memory is not the full device footprint.

Sources:
- docs/experiments/2026-10-27-world-memory/E6_TRAINING_COMPLETION.json
- docs/experiments/2026-10-27-world-memory/E6_COST_SUMMARY.csv
- docs/experiments/2026-10-27-world-memory/E6_COST_PROFILES.json

## Slide27: Pretrained initialization: a matched comparison

This update compares retained pretrained dynamics against scratch dynamics after exactly the same three thousand simulation training updates. Both use the same six hundred training sources per kind, batch size four, ten-frame training clips, mixed BF16 training, and frozen simulation encoder and decoder. The fit audit verifies all five hundred and sixty-six non-dynamics state tensors exactly equal, including normalization. Only dynamics initialization changes: two hundred and thirteen released tensors are retained unchanged at initialization and the action-input projection is remapped from eight to seven inputs. This is pretrained initialization plus fine-tuning, not the unchanged released checkpoint. Evaluation uses clean inputs with no gray mask, the same observed prefix and per-frame random streams, and FP32 math attention on H200. There is one fixed validation source for each static, moving and contact regime per kind. Every source is shown; frames are not independent experimental replicates. Object IoU averages all sixty-four target frames. Tool color IoU averages only frames containing orange GT pixels; missing predictions on those frames score zero. N/A means no orange GT appears in the entire interval. Original per-frame IoU assigns one when both masks are empty; those empty cases do not establish accurate tool tracking. Their false-positive counts and all metric denominators remain in the CSV. On these six development sources, rigid object IoU improves in each regime while rope object IoU declines in each regime. These are simple diagnostic color readouts, not material-point accuracy, perceptual realism or population-level significance. The comparison cannot by itself establish a memory limitation.

Sources:
- docs/experiments/2026-10-27-world-memory/PRETRAINED_ADAPTATION_RESULTS.json
- docs/experiments/2026-10-27-world-memory/PRETRAINED_ADAPTATION_SUMMARY.csv

## Slide28: Rope: scratch vs pretrained initialization

These are the three prespecified rope development sources, arranged as static, moving and contact. Each video shows ground truth, scratch dynamics and pretrained initialization followed by the same fine-tuning budget. The ground-truth stream is an evaluation reference and never enters future prediction. Both native forecasts receive actual RGB only for frames twenty-three through thirty-one, then generate frames thirty-two through ninety-five under the same recorded actions. The videos are ten-frame-per-second inspection previews rather than proof of a physical timing claim. Lossless prediction arrays were scored before preview compression. All original numeric diagnostics and all three source videos have been retained, including failures. One visually improved source cannot establish a general result, and color overlap alone cannot establish photorealism. Natural environmental occlusion and controlled memory interventions remain separate acceptance gates.

Sources:
- docs/experiments/2026-10-27-world-memory/PRETRAINED_ADAPTATION_RESULTS.json

## Slide29: Rigid: scratch vs pretrained initialization

These are the three prespecified rigid development sources, arranged as static, moving and contact. Each video shows ground truth, scratch dynamics and pretrained initialization followed by the same fine-tuning budget. The ground-truth stream is an evaluation reference and never enters future prediction. Both native forecasts receive actual RGB only for frames twenty-three through thirty-one, then generate frames thirty-two through ninety-five under the same recorded actions. The videos are ten-frame-per-second inspection previews rather than proof of a physical timing claim. Lossless prediction arrays were scored before preview compression. All original numeric diagnostics and all three source videos have been retained, including failures. One visually improved source cannot establish a general result, and color overlap alone cannot establish photorealism. Natural environmental occlusion and controlled memory interventions remain separate acceptance gates.

Sources:
- docs/experiments/2026-10-27-world-memory/PRETRAINED_ADAPTATION_RESULTS.json

## Slide30: Natural occlusion: development gate

This is a development gate on physical ground truth and geometric occlusion, not a learned world-model result. Seeds forty thousand through forty thousand and two are development sources. All candidates and failed cases are retained, and the selected candidate is the first prespecified candidate that passes every gate on all three seeds. A noncolliding static three-dimensional board blocks camera rays without changing the physical trajectory. Replaying the scene with and without the board checks exact position and velocity invariance. The complete gate requires finite bounded states, no simulation warnings, an uncovered thirty-two-frame prefix, at least ten consecutive fully covered query frames, at least ten consecutive uncovered reappearance frames, at least three centimeters of hidden-interval motion, and at least one centimeter of rope pair-distance change. Coverage here refers only to eight fixed material-point camera rays. It does not establish full-object pixel occlusion or exclude self-occlusion; renderer segmentation and depth verification are required before formal memory experiments. Changing contact tools on development data is scene engineering, not a test result. No failed scene is silently removed from a formal evaluation.

Sources:
- results/world_memory/natural_development_v4/report.json

## Slide31: A clear board view can still hide the object

This is a failed physical GT scene, not a learned-model forecast. The board-relative occlusion ratio reaches zero while only one or two rope pixels remain in the board-off reference: the tools still hide the rope. Saved point visibility is zero in late frames. Old depth samples were not stored, so that old visibility output was inspected but not independently reclassified. Pixel denominators and intervals were independently checked. We retain the historical weak-gate measurement but reject it as usable reappearance. V5 fixes the tool motion and requires sufficient object area, known-visible fixed queries, contiguous return, and motion and deformation during the actual full-pixel interval.

Sources:
- docs/experiments/2026-10-27-world-memory/NATURAL_DEVELOPMENT_V4.json

## Slide32: Natural rope GT passes stronger development gates

The first prespecified rope candidate passes all three development seeds. Full board occlusion needs at least twenty reference pixels and ninety-nine percent occlusion. Return needs at least half the initial median area, no fewer than twenty pixels, four known-visible material points, and ten consecutive eligible frames. The source minima are ninety-three, eighty-nine and eighty-seven pixels, with five, seven and four known-visible points. Hidden motion is about one hundred forty-six, two hundred nineteen and two hundred eight millimeters. Shape change is maximum mean change across twenty-eight point-pair distances relative to the first full-pixel frame. Independent readback restores forty-six thousand eighty XYZ scalars and fifteen thousand three hundred sixty camera depths, plus thirty thousand seven hundred twenty visibility and knownness labels each from saved depth samples. This checks classification arithmetic, not an independent rasterizer. Six other rope cases and all three rigid cases fail stronger gates. All are retained. This is development GT acceptance, not a held-out model or memory result.

Sources:
- docs/experiments/2026-10-27-world-memory/natural_v5/report.json
- docs/experiments/2026-10-27-world-memory/natural_v5/summary.csv

## Slide33: Visible history → hidden motion → reappearance

Both panels use the same saved physics. A passive board is present from the beginning; no extra occluder action bit switches it. Blue is rope, orange is pusher geometry, gray is the board. The tools withdraw after pushing and the rope becomes visibly measurable again. Ten-frame-per-second playback matches the recorded action intervals. All three fixed sources are shown; none was selected for visual appeal. This scene validity is a prerequisite: current-RGB reconstruction and clean native dynamics still need acceptance before history interventions. Rigid scene construction and matched cloth folds remain unfinished. These movies contain no IWS predictions.

Sources:
- docs/experiments/2026-10-27-world-memory/natural_v5/report.json

## Slide34: Partial occlusion with released PushT weights

This is a new pilot using unchanged released pusht_cam1 weights and original real-robot recordings, not the scratch-trained simulator from earlier slides. The pink T moves upward and rotates. Fixed horizontal black strips of three heights change actual encoder inputs. Both sources were selected for upward motion before model outputs, and are development data. All actions, source timestamps and seed-zero per-frame noise are paired. Native clean only observes frame zero; the P1 clean and three masked conditions predict and save frame t before encoding the real observation at t. The current observation is available only for t plus one onward. History contains at most nine prior observation latents and is replaced by the interface. Wide strips already touch the T at frame zero, and episode two wide never fully clears. These are synthetic partial-occlusion/OOD probes, not a physical bridge or a test of memory capacity. Input movies contain no model results.

Sources:
- docs/experiments/2026-10-27-world-memory/pusht_partial_v1/audit.json
- docs/experiments/2026-10-27-world-memory/pusht_partial_v1/report.json

## Slide35: Black-bar inputs affect pixels outside the bar

The table excludes reconstruction frame zero and evaluates every following prediction. For each strip condition the clean control is recomputed on exactly the same outside-strip pixels, so the comparison does not merely penalize a deliberately black region against a clean photograph. RGB is scaled to zero through one, squared differences are averaged over pixels, channels and frames, and values are multiplied by one thousand for readability. Ratio is masked-condition outside-bar MSE divided by the matched P1-clean outside-bar MSE. All six cases have larger error; episode two medium is worse than wide, so monotonicity is not supported. Maximum cover is a fixed magenta-color heuristic in the original recording, not 3D visibility or material-point GT. No condition reaches ninety-nine percent proxy coverage; all are partial, not full, occlusions. Two development clips and one sampling seed cannot establish a population effect, statistical significance or a memory mechanism. Independent readback checked 7480 numeric/array entries with zero difference, full video decoding, exact inputs/actions/source times, artifact hashes, and completed Slurm steps.

Sources:
- docs/experiments/2026-10-27-world-memory/pusht_partial_v1/audit.json
- docs/experiments/2026-10-27-world-memory/pusht_partial_v1/report.json
- docs/experiments/2026-10-27-world-memory/pusht_partial_v1/summary.csv

## Slide36: PushT episode 4: clean vs partial inputs

Read the five columns from left to right as the original real photograph, P1 clean, narrow strip, medium strip and wide strip predictions. Only the reference is ground truth; the other four are model outputs. No black bar has been pasted onto the generated outputs. Inputs and full three-column per-condition movies are in the experiment report. Human inspection finds recognizable real-domain appearance in clean predictions, but some masked frames have distorted or incomplete T shapes and implausible strip-associated structures. Even frame-zero autoencoder reconstruction need not preserve a pure black strip, so the artifacts cannot all be attributed to memory. Episode four ultimately clears all three strips; episode two wide remains partly intersecting throughout this clip. There is no fully hidden phase or hidden physical-state GT here. This pilot establishes an input-robustness issue under this specific P1 interface and suggests masked-image codec controls before any history-ablation claim. The complete 200 or 96 source frames are shown at ten FPS for inspection, with source timestamps printed. Playback FPS is not the acquisition rate.

Sources:
- docs/experiments/2026-10-27-world-memory/pusht_partial_v1/audit.json
- docs/experiments/2026-10-27-world-memory/pusht_partial_v1/report.json

## Slide37: PushT episode 2: clean vs partial inputs

Read the five columns from left to right as the original real photograph, P1 clean, narrow strip, medium strip and wide strip predictions. Only the reference is ground truth; the other four are model outputs. No black bar has been pasted onto the generated outputs. Inputs and full three-column per-condition movies are in the experiment report. Human inspection finds recognizable real-domain appearance in clean predictions, but some masked frames have distorted or incomplete T shapes and implausible strip-associated structures. Even frame-zero autoencoder reconstruction need not preserve a pure black strip, so the artifacts cannot all be attributed to memory. Episode four ultimately clears all three strips; episode two wide remains partly intersecting throughout this clip. There is no fully hidden phase or hidden physical-state GT here. This pilot establishes an input-robustness issue under this specific P1 interface and suggests masked-image codec controls before any history-ablation claim. The complete 200 or 96 source frames are shown at ten FPS for inspection, with source timestamps printed. Playback FPS is not the acquisition rate.

Sources:
- docs/experiments/2026-10-27-world-memory/pusht_partial_v1/audit.json
- docs/experiments/2026-10-27-world-memory/pusht_partial_v1/report.json

## Slide38: Masked inputs already distort the image codec

The same released checkpoint, observations, black strips and target-frame decoder noise are used. All eight new conditions execute encoder and decoder only, zero dynamics. Current AE encodes actual masked RGB at t and is privileged; raw persistence uses only masked RGB at t minus one. The table uses the same outside-bar pixels within each row and excludes frame zero. Current AE outside-bar error is 4.98 to 7.83 times its exact same-ROI clean AE control in all six masked conditions. This establishes image degradation in the combined encoder-decoder pipeline without dynamics, but does not isolate encoder versus decoder, prove OOD is the sole cause, or imply dynamics has no problems. Clean P1 beats raw and encoded persistence on both clips. Under masks, P1 beats raw persistence in only two of six conditions, but encoded persistence in four of six; retain both. These baselines have different information than privileged AE, so errors cannot be additively decomposed. Independent readback checked 15448 numeric/array entries with zero difference, exact parent frame-zero RGB and latents on matching hardware, zero dynamics counts, full eight-video decode, hashes and actual Slurm completion.

Sources:
- docs/experiments/2026-10-27-world-memory/pusht_partial_codec_v1/audit.json
- docs/experiments/2026-10-27-world-memory/pusht_partial_codec_v1/report.json
- docs/experiments/2026-10-27-world-memory/pusht_partial_codec_v1/summary.csv

## Slide39: Inspect reconstruction before attributing failure

These movies show unchanged outputs, with no output overlay. The first column is the actual black-strip image, second current-image AE reconstruction, third previous-image AE persistence with target-frame decoder RNG, and fourth the cached P1 prediction. Current AE has already seen real RGB at the target frame, so it is explicitly privileged. Human inspection shows that AE can reconstruct a black strip as implausible arm-like structures, and under wide masks the T can be distorted even without dynamics. P1 can introduce further distortions, but its different temporal information prevents a simple subtraction-based causal decomposition. The simple persistence controls and all eight videos, including clean and episode two, are in the report. These findings strengthen the reason to keep synthetic-mask robustness separate from physical-memory claims.

Sources:
- docs/experiments/2026-10-27-world-memory/pusht_partial_codec_v1/audit.json
- docs/experiments/2026-10-27-world-memory/pusht_partial_codec_v1/report.json

## Slide40: Cloth folds behind identical observations

All four video columns are MuJoCo physical GT: A board-off reference, B board-off reference, A board-on observation and B board-on observation. The board-off reference is privileged and must never enter a normal model input. The scene, 81-vertex mesh and initial state are identical. Pre-release folding actions differ to create left-over-right versus right-over-left material configurations. Four corner grasps release at frame seventy-five, while the implicit cloth edge equality remains active; all actions match exactly from frame seventy-five onward. All three fixed development seeds have 25 full frames127 through151 with exact entire board-on RGB equality, followed by45valid return frames185 through229. The table measures mean 3D distance of the same eight material IDs across the two GT worlds, not prediction error; left-minus-right material height remains positive in A and negative in B. Independent CPU replay recomputed all six worlds, 22080 visibility labels,11040 self-occlusion labels and111780board-vertex labels, with zero vertex/projection/strain differences. Saved segmentation masks were read back, not independently rerendered. Earlier disabled-mesh and excessive-strain failures remain preserved. These results validate stimuli for Experiment B, but learned cloth codec/clean dynamics, counterfactual forecasts, memory swaps and held-out tests remain unfinished. Generated latent history can preserve information not visible in the current RGB; identical images do not imply identical native latent state.

Sources:
- docs/experiments/2026-10-27-world-memory/matched_cloth_v1/audit.json
- docs/experiments/2026-10-27-world-memory/matched_cloth_v1/primary_report.json
- docs/experiments/2026-10-27-world-memory/matched_cloth_v1/summary.csv

## Slide41: IWS Web Demo — PushT Failure Cases

Reserved for the presenter’s own web-demo recordings and observations. No failure mechanism, screenshot or measurement has been fabricated for this page.

Sources:


## Slide42: IWS Web Demo — Rope Routing Failure Cases

Reserved for the presenter’s own web-demo recordings and observations. No failure mechanism, screenshot or measurement has been fabricated for this page.

Sources:

