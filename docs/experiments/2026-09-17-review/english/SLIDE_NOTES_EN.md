# English PhD progress review

29 core slides + 8 backups. The PDF is a shared-layout preview, not a native Office export.

## 01. Executive Summary

Executive summary. The six real clips show a descriptive rigid/deformable gap, including for the newly evaluated CoWTracker. Geometry interventions and structural-prior ablations identify actionable mechanisms, but deformation itself has not been causally isolated. Better traces have not yet been shown to improve forecasting. Prioritize reliable geometry and persistent material identity, then test downstream benefit using matched-data label interventions. This deck preserves the frozen accuracy evidence and adds a separately documented same-host L40S replay.

Sources / provenance:
17 SEP 2026  |  Controlled inference + material-identity diagnostics  |  No training

## 02. Three links in the argument: evidence reaches link 2

There are three distinct research claims. Tracking measures observed motion; forecasting predicts unseen future motion. We have observed sample gaps and intervened on trace-generation errors, but have not replaced world-model training targets. A noisy teacher does not impose an identical hard error floor on a student: random noise may average out, whereas systematic identity swaps are more concerning. μ0: https://arxiv.org/abs/2606.13769 .

Sources / provenance:
μ₀: arxiv.org/abs/2606.13769  |  docs/Experiment_Summary_zh_TW.md

## 03. Six trackers: different signals, different dependencies

Introduce the trackers before the experimental results. The first three output native 3D trajectories; the last three output 2D tracks and need external geometry for 3D evaluation. TrackDeform3D uses an explicit object graph, while the neural methods do not impose explicit material connectivity. The table describes mechanisms and input dependencies, not an accuracy ranking. SpatialTrackerV2 supports a full RGB system and supplied-geometry tracking; our controlled DOT experiments use supplied geometry. Visibility prediction does not by itself prove material re-identification. Training data and quantitative evidence are deferred to the later six-method matrix.

Sources / provenance:
https://arxiv.org/html/2603.17068v2 ; https://arxiv.org/html/2504.14717v1 ; https://arxiv.org/html/2507.12462v1 ; https://arxiv.org/html/2410.11831v1 ; https://arxiv.org/html/2506.07310v1 ; https://cowtracker.github.io/ .

## 04. Three datasets, three different questions

The six real clips contain ALOHA tissue, shirt folding and table wiping, plus a block, tray and cube. Their reference is sparse, single-annotator 2D material-point annotation. LSFO uses 20 synthetic clips in eight source groups and is not a dedicated cloth benchmark. DOT accepts only C01/C05, the first 120 frames and 36 initial graph nodes. Its depth and masks derive from reference meshes. The datasets answer complementary questions; do not compare their absolute scores.

Sources / provenance:
Six_Clip_Comparison_Results_zh.md  |  phase1/RESULTS.md  |  phase2/PROTOCOL.md

## 05. 2D metrics: position accuracy and visibility

Scale x and y errors by 256/W and 256/H before taking Euclidean distance. V includes only post-query GT-visible samples with a position label. PCKτ = mean over V of [e < τ]; δ averages thresholds 1, 2, 4, 8 and 16 pixels. Evaluate positions even when the model predicts hidden. For Jaccard, TP requires both predicted visibility and correct position; FP is predicted visible but GT-hidden or positionally wrong. Jτ = TP/(|V|+FP), averaged across thresholds for AJ. Exclude ambiguous, unlabelled and query-frame samples; never interpolate GT. Missing positions fail PCK. Compute each clip first, then weight clips equally. In the example B is also outside the 4-pixel threshold; its hidden prediction creates no extra FP.

Sources / provenance:
scripts/metrics.py  |  sparse-tapvid-first-v1  |  Official TAP-Vid formula parity checked

## 06. The deformable gap extends beyond the μ0-style pipeline

Original rigid−deformable δ gaps include 29.82 pp for progressive TAPIP3D, 37.38 pp for continuous TAPIP3D and 26.37 pp for AllTracker. CoWTracker gives 38.14% versus 71.16%, a 33.03 pp gap. Its deformable AJ of 26.54% is slightly below AllTracker's 27.22%. These are system comparisons, not architecture-controlled tests: scene, texture, object size, speed, occlusion, temporal access and compute differ. Our μ0-style extraction is a reconstruction, not an exact reproduction of full TraceExtract. CoW uses window 16, width 560 and FP16, not default context.

Sources / provenance:
results/common_metrics.json  |  Human reference v0; no matched-material design

## 07. Removing the hardest wiping clip does not remove the gap

This is a development-set sensitivity analysis. Removing the difficult wiping clip leaves gaps of 27.55 pp for continuous TAPIP3D and 15.33 pp for AllTracker. Full-set results remain primary. Leave-one-out deletes one clip from either group and preserves the other clips; the minimum/maximum range is not a confidence interval. AllTracker improves over continuous TAPIP3D by about 11 pp more on deformable than rigid clips, but this descriptive interaction remains confounded by scene differences.

Sources / provenance:
results/common_metrics.json  |  review/six_clip_sensitivity.json  |  Post hoc descriptive analysis

## 08. Visible-point positions differ, not just visibility thresholds

Position metrics do not filter by predicted visibility, so visibility thresholds cannot fully explain δ gaps. The curves distinguish coarse from precise localization. They do not identify folding, contact or occlusion as causes: no independent dense event annotation exists here. Finite coordinates do not imply correct material identity. Sparse single-annotator uncertainty matters especially at the strict 1-pixel threshold.

Sources / provenance:
results/common_metrics.json: group_macro.pck  |  δ ignores predicted visibility

## 09. Why do 2D trackers score better on our annotations?

Two observations have local support: AllTracker's deformable δ exceeds continuous TAPIP3D by 13.85 pp, and changing depth processing or initialization changes the same TAPIP3D model's projected 2D score. The entire difference therefore cannot be assigned to learned correspondence. Direct RGB tracking avoids this depth-to-matching feedback, although its 3D lifting remains vulnerable. Resolution, training diversity, real-domain transfer, temporal context and occlusion handling remain hypotheses rather than isolated causes. SpatialTrackerV2's published 2D/3D-branch ablation is an external clue, not a replacement for local controls. CoW's higher δ but slightly lower AJ than AllTracker also separates position quality from usable visible supervision.

Sources / provenance:
Six-clip scores; LSFO fixed-query depth interventions; SpatialTrackerV2 Sec. 4.3

## 10. Chunking and support points do not fully explain the gap

These interventions weaken single-cause explanations but do not eliminate each factor. Continuous tracking removes external tracker reinitialization while retaining chunked VGGT geometry. The DINO experiment adds 64 support points to the same human probes; it does not evaluate DINO-selected material points. Near-zero lift-and-reproject error on the six clips only validates coordinate conversion, not depth. The initial reference-depth drop motivated explicit initialization and resampling controls.

Sources / provenance:
Six_Clip_Comparison_Results_zh.md  |  First-batch and phase2 results

## 11. Depth initialization and sampling can change the ranking

The left panel initializes from input depth. Native variants do not read GT trajectory depth, but still use supplied depth and reference cameras, so they are not pure monocular deployment results. The right panel shares privileged GT 3D queries. GT-init bilinear 85.88%→nearest 88.26% shows that subsequent depth processing matters; original 77.95%→87.54% shows a practical pipeline correction can narrow the average gap. Depth-dependent ROI changes too, so this is a pipeline intervention rather than a single-operator isolation. Camera error is not intervened on. In the fixed depth strata, GT-init bilinear→edge-aware gains are 3.28 pp at depth boundaries and 2.26 pp elsewhere; improvement is not confined to boundaries, and strata are not randomized.

Sources / provenance:
phase2/depth_summary.json  |  80 common-GT-init + 40 native-input-init runs

## 12. Typical 3D errors improve, but outlier tails remain

The median column averages per-clip medians; it is not a pooled median. Native depth improves typical errors, while outliers dominate mean EPE. GT 2D lifting still has mean 3D EPE 4.4542, showing that correct pixels alone do not guarantee correct 3D. Possible causes include depth/trajectory-reference consistency, boundary mixing and surface/query mismatch, not only the learned depth estimator. Values use dataset units, not millimeters.

Sources / provenance:
phase2/depth_summary.json  |  3D uses dataset units; not mm

## 13. TrackDeform3D: geometric and motion constraints

TrackDeform3D combines RGB-D geometry, graph structure and motion consistency. We replay its released core, not the full segmentation and data-collection pipeline. The paper assumes an unoccluded object. Its main table measures edge and surface errors rather than independent material-point trajectories; its F<10 is a frame-threshold statistic, not a generic point-cloud precision/recall F-score. Historical CPU core rates of about 1.88/0.96 FPS on fabric/T-shirt exclude data loading, mask generation, rendering and evaluation. They are historical context, not the same-host L40S comparison on slide 21. The local T-shirt EE toggle is a no-op in the executed path and cannot establish that active EE constraints are useless. https://arxiv.org/abs/2603.17068 ; https://github.com/roahmlab/trackDeform3D-core-tracking .

Sources / provenance:
arxiv.org/abs/2603.17068  |  github.com/roahmlab/trackDeform3D-core-tracking  |  Local 15 runs

## 14. 3D evaluation: track the material point, not just the surface

Bind each query to its initial mesh triangle and barycentric weights, then follow that material location. Do not reassign the nearest surface each frame. Material error is ||predicted XYZ−GT XYZ||. EPE averages finite outputs on GT-visible samples; coverage is the finite fraction of that set. PCK@2% uses e/diag0 < 0.02, with missing predictions treated as infinite error. diag0 is the initial 36-node graph bounding-box diagonal, not each frame's extent or depth. Shape consistency is a different question: a point can slide along the cloth while remaining near its surface.

Sources / provenance:
scripts/evaluate_dot_phase2.py  |  GT visible masks; post-initialization samples

## 15. DOT: compare material accuracy with validated execution

All six methods are rescored from the same-host L40S replay at stride 1, with common material queries and GT. SpatialTracker uses the corrected FP32 attention path; its original skipped-attention results are invalid. Native settings differ, and TrackDeform remains CPU-based on the same host. Full-visible-set PCK counts missing outputs as failures; finite-only EPE can produce a different ranking. RGB trackers use strict depth lifting here. The following lifting intervention remains the original frozen-2D diagnostic and shows why strict-lift rankings do not isolate correspondence.

Sources: docs/experiments/2026-09-17-l40s/results.json; SPATIAL_CORRECTION.md

## 16. Frozen 2D tracks, different lifting: different 3D rankings

This adaptive control was added after CoWTracker showed low finite EPE but coverage-limited PCK. Strict bilinear lifting requires surrounding depths to be valid. Nearest uses the nearest native pixel. Bounded nearest falls back only when that pixel is invalid, choosing the closest valid depth within a fixed 1.5-native-pixel radius. It backprojects along the original predicted ray: no UV shift, GT-based depth selection or radius sweep. C01 CoW bounded PCK is 97.52%, versus original TAPIP3D 93.20%; C05 All/Co reach 100%, CoW 99.91%, versus TAPIP3D 99.44%. These reference-depth, nearly unoccluded development scenes do not establish monocular or occlusion performance. The intervention rejects a correspondence-only interpretation of strict-lift rankings.

Sources / provenance:
review/lifting_coverage.json; adaptive single-radius diagnostic; reference depth, nearly unoccluded DOT

## 17. SpatialTrackerV2: validate execution before judging the model

The released FP32 Attention.forward forces Flash-only SDPA and catches an unsupported-kernel exception without computing attention. It then projects the unchanged input. Thus the original native-3D scores and their branch-level interpretation are invalid model measurements. Corrected inference uses mathematically equivalent FP32-compatible SDPA with failures propagated, checked against explicit attention at atol 1e-5 / rtol 1e-4. Weights, precision, depth, queries, windows and support settings are unchanged. This is a necessary execution correction, not accuracy tuning. Show before/after only to audit the implementation failure; use corrected scores in comparisons. Other trackers are unaffected. The original mask controls were also produced under the faulty path and cannot support model-level conclusions. The numerical smoke test preserves CPU/CUDA RNG state, so support-point sampling is unchanged. The archived preliminary correction is excluded.

Sources: docs/experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md; results.json; scripts/review_spatial_attention.py

## 18. Residual errors lie mainly along the cloth surface

Let e be prediction minus GT and n the current GT triangle unit normal. The normal component is (e·n)n and the tangential component is e−(e·n)n. Report the tangential fraction of squared error energy, not the fraction of erroneous points. Nearest-mesh surface distance is a separate measurement. TrackDeform3D residual energy is almost entirely tangential despite low surface distance, showing that surface consistency is insufficient for material identity. Reference-depth lifting is near the reference surface partly by construction. A local tangent plane is not a geodesic metric; do not extrapolate these two scenes to severe folding or occlusion.

Sources / provenance:
review/surface_identity_diagnostic.json; fixed material binding; two DOT development scenes

## 19. Edge priors help material tracking, but are insufficient

This predeclared intervention changes edge_weight from 0.5 to 0 only after identical initialization. Seed, depth, mask, iteration counts, contour anchors and other operations are held fixed. Edge RMSE measures predicted edge lengths against initial graph rest lengths; material EPE uses independent GT. Both worsen when edge forces are disabled, so the prior benefits more than its own shape objective. This does not establish fixed edge lengths as appropriate for stretchable fabric or strong bending. Only two short development scenes are tested.

Sources / provenance:
review/extended_dot_results.json; scripts/run_review_edge_ablation.py; no parameter tuning

## 20. Corner re-detection is not the full cause; erosion trades off errors

The initial hypothesis blamed corner replacement for changing material identity. Disabling it barely changes the error: retain this negative result. Removing contour erosion reduces corner EPE from about 7.7 to 2.3, but raises all-node EPE from about 1.6–1.7 to 2.4–2.5. Disabling both does not fix overall tracking either. This page explicitly uses all-node means to reveal that tradeoff, not the GT-visible primary score. Erosion contributes to corner bias, but its removal is not a complete method.

Sources / provenance:
phase2/dot_results.json  |  No-corner predeclared; no-erosion adaptive follow-up

## 21. Lower input frequency is not a universal explanation

Historical official-sample results: nominal T-shirt 30→5 Hz raises matched-time edge RMSE from 1.947 to 7.688 mm; fabric changes from 2.243 to 2.299 mm. Capture timestamps are not independently verified. DOT material tracking does not show a universal collapse, and performance is not uniformly monotonic with input stride. Motion, geometry and metrics differ, so these observations are not contradictory. The same-host L40S replay evaluates all six methods at the same 19 post-query source timestamps; missing outputs fail PCK. Input stride is distinct from execution throughput. In the corrected replay, SpatialTrackerV2 matched-time PCK changes from 62.13% to 56.43% in C01 and 84.50% to 67.84% in C05 between strides 1 and 6. This is a method-dependent sensitivity, not a universal tracking collapse. All comparisons use the same physical L40S; the necessary attention correction used a second allocation on that device.

Sources / provenance:
phase2/dot_results.json  |  First-batch sensor-frequency matched timestamps
Same-host replay source: docs/experiments/2026-09-17-l40s/results.json

## 22. Input frequency, throughput and latency are distinct

Same-host L40S timing is a separate benchmark from the original mixed-hardware observations. Six methods run sequentially in one L40S host, with a second allocation for the necessary SpatialTracker attention correction; TrackDeform3D uses its released CPU core on that host. Native model resolution, precision and temporal access remain fixed and differ across methods. Stride-1 throughput is the median and range of three independent first-pass core measurements. Checkpoint loading is excluded, but the first inference call is included; this is not warmed steady-state latency. Adapter timing scopes differ: CoW includes window transfer/preparation/sparse extraction; AllTracker excludes external sparse extraction; CPU timing includes initialization. Segmentation, geometry generation and external lifting are excluded. Offline context waiting and camera-to-output latency are not measured.

Sources / provenance:
Per-run JSON timings; CPU core vs GPU forward are not a controlled hardware race
Same-host replay source: docs/experiments/2026-09-17-l40s/results.json

## 23. Six methods: available cues and demonstrated capabilities

“No material graph” means no explicit object/material connectivity, not absence of learned spatial priors. Predicting visibility does not establish material re-identification. TrackDeform3D's core is training-free but requires depth, masks and a graph and assumes no occlusion. TAPIP3D's Kubric tracker inherits a pretrained CoTracker3 encoder. CoW's Kubric-only task training inherits VGGT pretraining; it is not a claim that no other data were used. SpatialTrackerV2's 17 datasets do not all provide material trajectories. Local numbers are rounded percentages from two DOT scenes; arrows show strict→bounded lifting, not a change of RGB correspondence. SpatialV2's numbers use corrected FP32 attention in supplied-geometry native-3D mode; the original scores are withdrawn. Other rows retain the original valid study. Method names explicitly label 2D versus native 3D trackers. External depth lifting supplies the 3D scores for CoTracker3, AllTracker and CoWTracker. Sources: https://arxiv.org/html/2603.17068v2 ; https://arxiv.org/html/2504.14717v1 ; https://arxiv.org/html/2507.12462v1 ; https://arxiv.org/html/2410.11831v1 ; https://arxiv.org/html/2506.07310v1 ; https://cowtracker.github.io/ .

Sources: METHOD_COMPARISON.md; SPATIAL_CORRECTION.md; same-host results.json

## 24. B-splines: a bottleneck, or smooth preservation of errors?

No-training representation diagnostic using the official μ0 cubic B-spline basis, H=32 and D=10. Anchors 0/32/64 define non-overlapping future blocks. Fit anchor-relative fixed-camera u/W, v/H and z/initial-diagonal with masked least squares and a zero anchor row. No clipping, regularization or arc-length retiming: this is not exact full TraceExtract preprocessing. GT compression EPE is 0.337/0.225. Frozen-teacher errors persist or increase slightly after fitting. Raw/fitted comparisons use the same finite samples within each method; denominators may differ across methods, so this is not another ranking. GT compression and teacher error are not additive error components.

Sources / provenance:
review/spline_diagnostic.json  |  Official bspline_basis.py; μ₀-style fit, not full TraceExtract reproduction

## 25. What kind of correctness does a world model need?

When trace i is supposed to represent the same physical point over time, identity swaps splice different motions into one target. Depth bias can distort contact and relative positions. Spline fitting can turn a jump into smooth but incorrect motion. Not every world model requires dense material correspondence: point-set reconstruction can use permutation-invariant losses. Choose the required supervision fields from the downstream objective. Offline teachers may use future video, but world-model history must obey inference-time observability to avoid leakage.

Sources / provenance:
μ₀ / TraceGen trace supervision; local material/surface/spline diagnostics; proposals clearly separated

## 26. What does the evidence support, and what is still missing?

This is the central claim audit. The first row supports a descriptive sample gap. The second lacks an isolated deformation effect. Geometry interventions reject a correspondence-only explanation, but do not quantify the fraction of real-cloth error attributable to geometry. A relevant deformable tracker is not an already validated solution. Teacher-to-world-model effects remain a plausible mechanism; a correlation between teacher and student errors cannot replace a label intervention.

Sources / provenance:
Six-clip audit + P0–P3 + 2026-09-17 offline diagnostics

## 27. Three core questions to guide the next method

P1 concerns correspondence–geometry coupling; P2 concerns shape priors that do not uniquely identify material points; P3 concerns which systematic teacher biases transfer to forecasting. Each question has a candidate, a simple baseline to beat and a failure criterion. Geometry constraints and occlusion motion priors already exist, including https://arxiv.org/abs/2011.00627 . Adding generic structure or temporal smoothness is not itself novel. Novelty remains unestablished and should rest on a specific failure mechanism, rigorous material GT and reproducible downstream effects.

Sources / provenance:
Proposals grounded in depth / material-identity interventions; novelty not established

## 28. Three further tests before training a new model

These are proposed, unexecuted follow-ups. First compare low/high deformation of the same object or render a rigid counterfactual from existing meshes, controlling or stratifying speed and occlusion; synthetic results do not establish real-world causality. Second stress-test clean targets under spline fitting and rigidity penalties, including rigid rotations: the implemented prior acts in normalized anchor-relative control-point space, not directly on physical XYZ distances. Third freeze 2D tracks and refine geometry; require material EPE and tail improvements on independent references, not just reprojection. Development scenes cannot become a held-out test after repeated selection.

Sources / provenance:
New proposals; not executed. Existing development clips must not become a claimed held-out test.

## 29. Return to forecasting: the minimal causal intervention

This is a proposed training intervention, not a completed experiment. M1–M4 share videos, queries, captions, history, initialization, steps, effective supervision count and seeds; initially replace only future targets. Split independent reference by scene/object. For multimodal forecasting, keep the sampling budget fixed. M3−M1 tests label quality under this recipe; M2−M1 tests the prior; interaction is (M4−M3)−(M2−M1), with uncertainty across seeds. Improvement only in M4 does not by itself prove an interaction. Small-scale fine-tuning cannot establish a universal pretraining ceiling. Action Experts use trace features; a control comparison should retrain them at equal budgets rather than merely inject oracle coordinates.

Sources / provenance:
Proposed labels × regularization intervention; no world-model training has been run

## 30. Appendix A | Six-clip results and sensitivity

Leave-one-out removes one clip from either group, preserving the remainder. The reported gap range is descriptive, not a confidence interval. This is a development-set robustness check. The original five settings have zero missing 2D coordinates, but can have wrong positions or visibility. Sparse single-annotator references, particularly at 1 pixel, still need uncertainty assessment.

Sources / provenance:
common_metrics.json  |  review/six_clip_sensitivity.json

## 31. Appendix B | Data validity and comparison boundaries

The pre-scoring DOT gate checks projection, scale and topology. C01's fixed TXT→PLY factor of 2 was verified on all selected frames; it does not establish metric units. The other eight scenes had inconsistent image-coordinate scales and were not silently corrected into the primary set. TAPIP3D depth/queries are normalized and scaled back for evaluation. RGB trackers use native-depth lifting. Models share physical initial graph queries, but differ in internal resolution, sampling and privileged inputs. Record these differences rather than calling the entire setup architecture-controlled.

Sources / provenance:
phase2/dot_gate.json  |  phase2/PROTOCOL.md  |  scripts/run_dot_phase2_gpu.py

## 32. Appendix C | Coverage can change EPE rankings

The four-method common-finite subset retains about 90.8% of visible GT in C01 and 91.7% in C05. A shared denominator explains how EPE rankings depend on output coverage, but full-visible-set PCK remains primary. This older four-method intersection is a secondary diagnostic, not a new six-method leaderboard. GT-2D lifting also loses boundary coverage under strict bilinear sampling; visible-pixel accuracy does not imply finite, correct 3D depth.

Sources / provenance:
phase2/dot_results.json  |  Same four-method finite intersection is secondary only

## 33. Appendix D | Oracle initialization and grouped statistics

With estimated depth, original initialization gives δ 86.07% and GT initialization gives 66.39%. Correct initial 3D may conflict with later erroneous geometry; preserve this negative result. Bootstrap groups merge adjacent clips/camera variants into eight sources. Native edge-aware minus AllTracker has a source-group mean of +0.71 pp and exploratory 95% interval [−0.96,+2.17]. The interval supports neither superiority nor equivalence. Source-group weighting differs from clip-macro weighting, and development-pilot selection limits confirmatory inference.

Sources / provenance:
phase2/depth_summary.json  |  phase2/depth_paired.json

## 34. Appendix E | B-spline protocol and limitations

The official basis supports D=4/7/10; GT fit error decreases with D on both scenes. D=10 errors are about 0.171%/0.113% of the initial graph diagonal, not a decomposition of teacher error. Fitting requires a finite anchor, enough finite samples and full-rank basis. Failed fits remain failures in PCK. Teacher fitting uses teacher predictions, not GT values; GT visibility is used for evaluation. The fixed 32-frame horizon is not μ0's full arc-length/semantic preprocessing.

Sources / provenance:
review/PROTOCOL.md  |  scripts/analyze_progress_review.py  |  spline_diagnostic.json

## 35. Appendix F | Which world models are directly relevant?

μ0 and TraceGen directly use automatic traces as targets and are the most immediate intervention candidates. PointWorld's authors describe contact-related behavior and annotation-noise hypotheses; these are qualitative clues, not a completed causal ablation here. ParticleFormer illustrates that point-cloud objectives need not require dense material correspondence. μ0's overall rigidity ablation is beneficial; deformable-subset exceptions remain untested. Sources: https://arxiv.org/abs/2606.13769 ; https://arxiv.org/abs/2511.21690 ; https://arxiv.org/html/2601.03782v1 ; https://arxiv.org/abs/2506.23126 .

Sources / provenance:
Primary sources verified 2026-09-17; full links in speaker notes and SOURCES.md

## 36. Appendix G | Occlusion evidence is too sparse for ranking

Read each point's original annotations chronologically. Reset previous state after ambiguous or unlabelled visibility to avoid connecting unknown intervals. Count a post-query visible position only when the immediately previous valid annotation was hidden/out-of-frame. The 22 deformable versus 3 rigid transitions are clustered in a few clips, not 25 independent experiments. Sparse timestamps do not identify occlusion end or recovery latency. DOT is nearly fully visible. Future tests should separate visibility classification, hidden localization and material re-identification after reappearance.

Sources / provenance:
review/annotation_events.json; single-annotator sparse reference; DOT visibility gate

## 37. Appendix H | Material GT and prediction overlays

Panel order: TrackDeform3D, TAPIP3D, SpatialTrackerV2, CoTracker3, AllTracker, CoWTracker. All predictions come from the same-host L40S comparison; SpatialTracker uses corrected attention and TrackDeform runs on CPU. Green is GT, red predictions, gray hidden points. Show finite in-frame predictions independently of model visibility. SpatialTracker shows native-3D projection; RGB trackers show native 2D, so overlays cannot validate lifting depth. Use the fixed final frame as poster. Playback is 15 FPS, not verified capture cadence. Both complete 120-frame H.264 videos are embedded.

Sources: results/l40s_comparison_20260917; results/l40s_spatial_corrected_20260917
