# Experiment log

## 2026-09-17 — Consolidated Traditional Chinese summary

Added `Experiment_Summary_zh_TW.md` at the user's request and linked it from the README. The document follows the experimental progression from evaluator calibration and six-clip 2D comparisons through depth interventions and DOT material-point ablations. It preserves negative results, coverage and unit caveats, and distinguishes completed experiments from unexecuted training proposals. No new inference or training was performed for this documentation update. Measurements were checked against the existing first-batch and phase-two reports.

## 2026-09-16 — Authorized inference-only 3D audit

The user approved execution, with Git and English documentation. No tracker or world-model training is authorized by this phase's protocol. The initial batch covers the existing six annotated clips, official TrackDeform3D samples, a 20-clip LSFOdyssey depth-control pilot, frame-rate sensitivity on fabric/T-shirt, and a minimal independent-reference availability check.

### Starting state

- The workspace had no top-level Git repository. Initialized `main`; existing external repositories retain their own histories.
- Existing code, configuration, documentation and tests are recorded as the baseline. Large datasets, checkpoints, generated media and environments remain outside Git. New compact experiment manifests and tables will be recorded under `docs/experiments/`.
- Six human-annotated development clips: three deformable and three rigid, single-annotator sparse 2D reference. Existing scores do not validate metric 3D coordinates.
- Existing executed RGB baselines include AllTracker and CoTracker3 online. CoWTracker is a separate proposed method, not an existing executed baseline.
- Cached VGGT depth/cameras are available for all six clips. Existing checkpoint and inference caches will be reused where possible.
- No Slurm jobs were running at the start of this phase.

### Protocol

1. Lift existing AllTracker/CoTracker3 predictions using the exact cached VGGT geometry. Preserve original query IDs, timestamps and 2D predictions. Flag invalid/out-of-image depth samples, retain visibility separately, and quantify round-trip projection error. Geometry is uncalibrated; do not report millimeter accuracy.
2. Reproduce TrackDeform3D fabric, T-shirt and rope samples. Record raw tracks, initialization/restarts, sensor geometry, masks and EE usage; shape agreement is not material-point accuracy.
3. On LSFOdyssey, fix dataset cameras and compare TAPIP3D versus AllTracker lifting, each with estimated versus reference depth. Use shared preprocessing and no accidental GT query-depth injection. First-frame-only scale calibration is an explicitly privileged diagnostic.
4. Measure core and end-to-end timings separately. Compare actual 30/15/10/5 FPS inputs at common timestamps; offline lookahead/smoothing must not be called real-time latency.
5. Independently audit DOT/VR-Folding availability before claiming material-point accuracy for TrackDeform3D. Do not treat a tracker-generated trajectory or nearest-surface error as independent trajectory GT.

### Execution record

Implementation, job IDs, errors, corrections and measured results will be appended below as they occur. No new experimental result is claimed in this initial entry.

### Completed: frozen six-clip lifting

- Slurm CPU job `5836804` completed 12 runs (six clips × CoTracker3 online / AllTracker).
- All manually annotated visible positions had an in-bounds, positive cached depth sample. This is depth availability, not depth correctness.
- Maximum lift/project round-trip error: 0.0000207548 source pixels. The original 2D tracks, visibility predictions and metrics are preserved unchanged.
- Outputs: `results/3d_audit/six_clip_lifting/`; compact tables and hashes: `docs/experiments/2026-09-16/six_clip_lifting.*`.
- Four targeted lifting/geometry tests passed, including depth holes, out-of-image samples and nonidentity camera transforms.

### Data acquisition and submitted pilots

- Downloaded LSFOdyssey test archive (387,877,372 bytes): 90 sequences, 40 frames and 256 source points per sequence. Froze 20 pilot clips using source-group round robin before inference. Dataset playback metadata is 24 FPS; no physical real-time claim is made from it.
- Submitted two-sequence GPU smoke pilot `5836814`; initially pending scheduler priority. Controlled depth runs use fixed dataset cameras, no edge filtering in either condition, and one reference-derived depth scale estimated on frame zero and frozen. VGGT uses one 40-frame local pass, avoiding within-sequence chunk transitions in this short diagnostic.
- Downloaded official fabric, T-shirt and rope samples with Drive IDs and SHA256 hashes recorded. Upstream TrackDeform3D commit: `9920060a76f7d750f98e429bd1e0f172150c9ffa`. Independent Python 3.11 environment frozen in `trackdeform_requirements.txt`.
- Submitted T-shirt `5836816`, fabric `5836817`, rope `5836818` CPU pilots. T-shirt failed before tracking: our imported-driver wrapper initially omitted the CLI's 9×9 class-constant setup, leaving an 8×8 graph. Fixed the wrapper to reproduce CLI setup; this was an integration error, not tracker evidence. Original failure log retained.
- Important upstream evaluation caveat: successful-frame conditioning and omission of zero-valued errors can change averages. Preserve the upstream summary but also report explicit successful/total frames and means that include valid zero errors.

### Independent-reference availability correction

- The DOT live Dataverse catalog includes `C01-10.zip`, `C11-20.zip`, and `C21-30.zip`, despite the project landing page saying cloth is not ready. Downloaded only `C01-10.zip` (841,749,486 bytes) and the README.
- The release includes normal RGB views, camera calibration, indexed 2D/3D surface correspondences, and per-frame recovered meshes. It does not list native sensor depth.
- Initial C01 first-frame reprojection check: median 0.108 px, maximum 0.286 px. C02 has a large mismatch under the first attempted interpretation (median 411 px); investigate view ordering/scaling rather than silently fitting trajectories to GT. Files and scenes are not assumed interchangeable.
- A mesh-rendered depth evaluation would be explicitly labeled reference-derived geometry. No independent material-point tracking accuracy has yet been measured.

### Completed: official samples and DOT diagnostic

- Official first-300-frame runs completed: rope `5836818`, fabric `5836817`, T-shirt corrected wrapper `5836826`.
- Measured core throughput (one initial run, 8 CPU threads): rope 30.90 FPS, fabric 1.87 FPS, T-shirt 0.98 FPS. These have different node counts/topologies and CPU hosts. All had 299/299 evaluable post-initialization frames; that is not a material-point accuracy score.
- Frame-rate/EE ablations and two additional 30 FPS repetitions were submitted as `5836832` (fabric) and `5836833` (T-shirt), constrained to each object's original CPU host. Reports compare shape metrics on common original timestamps.
- DOT C01 integration jobs `5836829` and `5836835` stopped on a PLY blank-line parser issue and a release coordinate-scale check, respectively. The parser was fixed; the data check revealed that the C01 TXT 3D coordinates are exactly half the PLY mesh coordinates. A fixed ×2 TXT-to-PLY conversion was verified on every selected frame. No model output was used to fit that conversion.
- DOT C01 job `5836837` completed frames 1–120. Tracker input is reference-mesh depth/mask; RGB is normal lighting and used for the overlay. Material binding is fixed triangle IDs plus barycentric weights from frame one, with no subsequent nearest-neighbor reassignment.
- C01 measured 3D EPE mean 1.611, median 0.787, P90 6.643 **PLY mesh units**, with 100% finite outputs. Mean 2D error is 0.887 px at 256-normalized resolution. Metric units and original FPS remain unverified; the overlay's 15 FPS is visualization playback only. This is a single privileged-geometry diagnostic, not a benchmark win.
- C01 calibration reprojection median 0.157 px / P99 1.338 px across all 120 frames. Other C01–C10 scenes have differing release scale/calibration consistency and were not silently corrected or pooled.
- Targeted plus existing project tests: 19 passed (`pytest -q tests`). Report generation must use `.venv-trackdeform/bin/python`, which contains Plotly; the original environment has no Plotly. A first report invocation in the original environment failed and was rerun in the dedicated environment.

### LSFOdyssey smoke pilot and reference-depth gate

- GPU job `5836814` completed the first two sequences on an L40S. Its requested duration was reduced to allow scheduler backfill; GPU runners now respect allocated CPU thread counts. Hardware/runtime are recorded per run.
- On the first sequence, GT-2D + reference-depth lifting had mean EPE 1.503 but median 0.013 dataset units; GT-2D + estimated depth had mean 0.357 and median 0.070. Thus an error tail reverses conclusions based only on the mean.
- Native supplied depth also disagrees with trajectory depth at some GT-visible points: first-sequence native relative discrepancy exceeds 10% for 3.22% of visible samples. Bilinear downsampling adds foreground/background mixing. Supplied depth must not be called a perfect oracle.
- Temporarily held the remaining 18-sequence job `5836830` while adding explicit diagnostics. All-visible metrics remain primary; an additional stratum requires both native and working-depth samples at GT UV to agree with trajectory depth within 5%. This threshold was introduced after the first pilot inspection and is labeled exploratory. It does not affect inference or remove points from full results.
- CPU job `5836852` rescored the two cached smoke runs with these diagnostics; `5836830` was released to continue the frozen remaining sequence list.
- Common-query sensor-sample baselines and input strides 1/2/3/6 are queued as `5836841` (fabric) and `5836842` (T-shirt), after the LSFOdyssey pilot and their corresponding CPU frequency runs. They use AllTracker, CoTracker3 and TAPIP3D, with the same sensor depth/calibration and initial graph nodes.

### Completed frequency sweeps; remaining inference scheduling

- Replaced the still-pending monolithic remaining LSFOdyssey job `5836830` with array `5836885_[2-19]%1` (ten-minute request per clip). The original job was deliberately cancelled before execution, not a model failure. The array allows only one GPU task at a time. Smoke indices 0–1 are reused.
- Official sweeps `5836832` (fabric, 12m56s) and `5836833` (T-shirt, 23m41s) completed. Together with rope, there are 15 completed CPU runs: native-rate repeats, EE removal, and 30/15/10/5 FPS inputs.
- At the same 49 source timestamps, T-shirt edge RMSE rises from 1.947 mm at 30 FPS to 7.688 mm at 5 FPS; fabric rises from 2.243 to 2.299 mm. This is shape consistency, not independent trajectory accuracy. Upstream Chamfer uses random surface/cloud samples; small differences can include sampling variation.
- Native-rate core throughput across three repeats is approximately 1.87–1.89 FPS for fabric and 0.91–0.99 FPS for T-shirt on their respective original CPU hosts. These are actual observations for this implementation/configuration, not material-only causal comparisons.
- Sensor baseline preparation jobs `5836963`/`5836964` failed an initial-depth guard: one fabric node and eleven T-shirt nodes could not be lifted from resized depth. Dropping them would remove difficult boundary points. Instead, the comparison retains all finite official initial graph nodes (36 fabric; 57 T-shirt) and supplies their shared initial 3D coordinates explicitly to TAPIP3D; RGB trackers receive the same graph's projections. Future depth holes are not filled. LSFOdyssey initialization is unchanged.
- Corrected preparation-only jobs `5836968`/`5836969` completed all four strides. Per-setting `initialization_audit.json` records usable initial depth and the initialization policy. Optional graph initialization checks reprojection agreement before inference.
- GPU sensor jobs retain IDs `5836841` and `5836842`; requests were reduced to 30 minutes to improve backfill. T-shirt depends on successful fabric completion to keep this phase serial on the GPU.
- Added CUDA synchronization and core-forward timing to RGB runners; model loading is excluded. These are single-call measurements including the first update, not three-repeat warmed latency benchmarks. Algorithm outputs and existing wall-time fields are unchanged.

### Depth diagnostics, material roles and review artifacts

- CPU job `5836992` completed a GT-point depth-sampling audit on all 20 frozen LSFOdyssey clips, without additional model inference. Equal-video mean fractions within 5% of trajectory depth: native nearest 94.39%, native bilinear 84.49%, 512-resolution nearest resize plus bilinear query 75.38%, current bilinear resize/query 60.38%.
- Thus depth resampling is a substantial contributor to the reference condition. Native depth also has inconsistencies. The present four-group experiment cannot establish a correspondence gap under perfect geometry. Full scores remain available, with explicitly exploratory depth-consistent strata; no difficult points were silently removed from the primary results.
- Paired statistics average by source group before bootstrap, merging adjacent clips and camera suffixes. These descriptive intervals are limited by few source groups and development-pilot selection; they are not confirmatory significance claims.
- DOT C01 material EPE by graph role: four corners 7.651, sixteen other boundary nodes 0.973, sixteen interior nodes 0.739 PLY units. This single-case pattern motivates investigating corner material identity; it does not yet prove a general tracker mechanism.
- Overlay jobs `5836883` and `5836973` completed for available predictions. LSFOdyssey overlays use GT green, predictions red for GT-visible points, and gray for GT-hidden predictions. Existing six-clip 3D viewers are labeled estimated/uncalibrated. DOT overlays were visually checked for projection alignment.
- Added an English runbook, generated report and local HTML artifact index. Source/input hashes and scheduler records are collected by `record_3d_provenance.py` (initial job `5837358`). Historical run metadata is retained; the current source snapshot is not misrepresented as the exact code of all earlier jobs.
- After adding optional sensor initialization and timing instrumentation, targeted geometry/metric checks passed again: 4 tests. The earlier complete suite passed 19 tests. No tracker or world-model training was run.
- Follow-up EE audit: T-shirt official/no-EE raw arrays are exactly equal (maximum finite node displacement 0 mm), while fabric differs by up to 48.948 mm. Inspection of released `tracker/cloth_tracker.py` shows that `ClothTrackerFull._track` constructs its fixed set from four re-detected geometric corners; it does not use the EE mapping established by its initialization mixin. The class docstring still describes EE behavior. The T-shirt result is therefore a no-op input ablation for this executed path, not evidence about the value of an active EE constraint. Upstream code remains unmodified.
- The DOT role plot shows a corner error jump from approximately 0.000013 PLY units at initialization to 7.197 on the first update. Prioritize an initialization-to-tracking point-definition check before attributing this pattern to accumulated drift. Role statistics/plots are reproducible with `plot_dot_material_errors.py`.
- Final review job `5837417` is scheduled after the sensor runs to regenerate overlays, matched-timestamp baseline tables, plots, paired diagnostics, provenance and the English report. It records expected versus actual output counts in `completion.json` and exits nonzero on incomplete output; submitting the job is not evidence of completion.
- Timing provenance: official sample RGB-D archives contain only `color` and `depth`, with no capture timestamps. The 30/15/10/5 FPS labels follow the official driver's nominal 30 FPS with strides 1/2/3/6. The primary intervention is therefore frame subsampling at fixed source IDs; actual wall-clock capture cadence has not been independently verified.
- LSFOdyssey completed all 20 clips without inference failures. Equal-video mean 2D delta average: AllTracker 0.87627, TAPIP3D with estimated depth 0.86074, TAPIP3D with supplied/resized reference depth 0.77954. Reference depth does not rescue tracking under this preprocessing; it is not a perfect-geometry correspondence test. Group-weighted paired statistics differ from equal-video means by design and are reported separately. Final LSFOdyssey overlay refresh job: `5837436`.
- Fabric sensor inference job `5836841` completed all four strides in 1m56s. First native-rate shape results show that naive 2D lifting has depth holes and larger edge errors; these scores are not independent material accuracy and graph constraints directly optimize related quantities.
- Added evaluator-only native-resolution sensor lifting for both 2D trackers, preserving their exact cached 2D predictions. Original 512×288 lifting results remain alongside the added diagnostics. This was motivated by the observed resampling issue and first fabric result, so it is post hoc. Finalization rescoring applies the same addition to all eight object/rate settings; no model inference is repeated for it.

### First batch completed

- Sensor GPU jobs completed successfully: fabric `5836841` (1m56s), T-shirt `5836842` (1m55s). All eight object/rate settings contain AllTracker, CoTracker3 and TAPIP3D predictions. Native sensor-depth lifting was added to every setting during final evaluation.
- Final review job `5837417` completed successfully (1m32s). `completion.json` confirms 20/20 LSFOdyssey clips, 8/8 sensor settings, 15/15 official tracker runs, 12/12 six-clip lifts, and 1/1 DOT diagnostic. No jobs remain queued or running for this batch.
- Review artifacts include 20 LSFOdyssey GT/prediction videos and interactive trajectory views, eight four-panel sensor prediction videos, six estimated-3D viewers for existing clips, DOT material-reference video/viewer/error plots, and common-timestamp frequency curves. Sensor videos are explicitly labeled as lacking material trajectory GT. Representative final-frame overlays and plots were visually inspected.
- Native-rate T-shirt AllTracker edge RMSE decreases from 100.442 to 34.680 mm when only lifting depth resolution changes from resized to native; valid-node coverage changes from 84.80% to 86.01%. This is direct evidence of a geometry-processing contribution, not a material-point accuracy claim. Similar improvements occur for CoTracker3. Retain the missing-depth coverage with all shape comparisons.
- One-call L40S core throughput at native input rate: fabric AllTracker 68.1, CoTracker3 53.4, TAPIP3D 46.1 FPS; T-shirt 66.0, 60.6, 44.2 FPS, respectively. These exclude loading, depth lifting and upstream depth/mask production. They include first-call effects and differing native model resolutions; they are not warmed real-time latency or a controlled comparison with CPU graph tracking.
- The first batch is complete within the explicitly documented measurement limits in `RUNBOOK.md`. The next proposed interventions are recorded in `FINDINGS.md`; they were not silently executed as an expanded training or benchmark campaign.


### 2026-09-17 — PhD progress-review extension

Completed 32 additional inference runs without training: CoWTracker on six real clips and eight DOT settings, SpatialTrackerV2 on eight DOT settings plus eight verified mask no-ops, and two TrackDeform3D edge-force ablations. Added fixed-2D depth-lifting controls, tangent/surface identity diagnostics, sparse occlusion-sample counts, depth strata and official-basis spline fitting. Full English records and reproducible commands: [review results](experiments/2026-09-17-review/RESULTS.md), [execution log](experiments/2026-09-17-review/EXECUTION_LOG.md), [runbook](experiments/2026-09-17-review/RUNBOOK.md).

The main conclusions concern geometry-sensitive rankings and the separation between surface consistency and material identity. Deformable/rigid sample gaps remain descriptive; no world-model bottleneck has been causally established. The Traditional Chinese discussion deck has 28 core slides, eight backups, source-linked speaker notes and a six-method comparison combining design facts with local experimental evidence.

### 2026-09-17 — English deck and same-device L40S replay

Produced an English 36-slide progress review with an executive summary first and explicit 2D/3D tracker labels in the six-method matrix. Replayed two DOT scenes, four input strides and three stride-1 first-pass timing repeats on the same physical L40S; TrackDeform3D runs on that host CPU. Retained 72 valid runs out of 96 attempts. Auditing surfaced an upstream SpatialTrackerV2 FP32 attention exception that silently bypassed attention; its earlier scores are withdrawn. Corrected equivalent attention passes numerical parity and preserves random support sampling. Corrected PCK@2% is 61.91%/84.85% on C01/C05. See [correction](experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md), [results](experiments/2026-09-17-l40s/RESULTS.md), and [English deck record](experiments/2026-09-17-review/english/README.md). No training; timings are core first-pass throughput, not warmed latency or full-pipeline frequency.

### 2026-09-17 — Traditional Chinese counterpart of the English deck

Translated the current 37-slide English deck into Traditional Chinese while preserving order, corrected results, figures and videos. Added Chinese speaker notes to every slide and exported a standalone notes document. Slide 3 introduces tracker designs before results; slide 23 retains the detailed evidence matrix. The builder verifies media-byte identity, page numbering, white backgrounds, notes presence and font glyph coverage. Presentation-only work; no new inference or training. Records and reproducible build instructions are in [the Chinese-deck directory](experiments/2026-09-17-review/zh_TW/README.md).

### 2026-09-23 — Property and evidence map

Added a [Traditional Chinese research map](Deformable_Tracking_Properties_Evidence_zh_TW.md) covering 47 candidate object properties, observation cues, and modeling choices across appearance/symmetry, intrinsic geometry/topology, material mechanics/contact, sensing, and temporal/supervision representations. Each entry distinguishes local intervention evidence, mixed outcomes, diagnostics, and untested hypotheses. Nine evidence records link back to the completed experiments with metrics and scope limits; five proposed inference-level studies target unresolved mechanisms.

The synthesis separates optical appearance from mechanical material properties, shape symmetry from material identity, edge regularization from measured inextensibility, and reference-derived depth from independent sensor ground truth. It excludes withdrawn SpatialTrackerV2 results and does not treat inactive EE toggles as evidence against contact cues. No new inference, training, or slide modification. Primary literature was checked for related geometry, occlusion, material-modeling, and invisible-marker approaches; literature evidence is not presented as a local reproduction.

### 2026-09-23 — Ranked integration proposal

Recorded a [top-five integration proposal](Deformable_Tracking_Top5_Integration_zh_TW.md): persistent material adjacency, distinctive appearance anchors, visibility-aware depth, separate bending/stretching constraints, and temporal identity continuity. This is a research-priority judgment, not a measured ranking. The proposal specifies a frozen-tracker refinement adapter, a graph × appearance ablation, matched geometry controls, independent evaluation, and cost reporting on L40S. It distinguishes topology from local metric constraints and avoids counting the edge ablation as separate proof of both. No implementation or experiment was launched.
