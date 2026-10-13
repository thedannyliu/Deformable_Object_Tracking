# Public-GT tracking scale protocol v1

Authorized 2026-10-13. One H10080GB in allocation6236387; serialize GPU inference,
parallelize acquisition/preparation. No training. Freeze source selection/configs
before metrics inspection; preserve all failed attempts. Runbook stream public_gt_scaling.

## Hypotheses and controls

H-init: identity-preserving loss can persist despite correct initial GT queries.
Main condition is exact frame-zero GT query, not future GT. All points retain IDs.
Matched sensitivity condition offsets the query by +8 normalized x pixels (or -8
if the positive offset leaves the image); score against ORIGINAL material identity.
This is a perturbation diagnostic, not annotation correction. Future visible
GT + fresh state is a privileged oracle, scored only after that anchor. Include
stationary-anchor and local motion denominators so near-static success is explicit.
H-recovery: after GT-defined occlusion, visible predictions can be wrong points;
report position, visibility and correct+visible separately. H-survival: short-window
oracle success need not survive subsequent motion/occlusion. No claim of a memory
mechanism from reset alone. Candidate diagnostics are separate from baseline runs.

## Sources and independent units

DOT: released normal-light camera1 RGB, fixed mesh vertex IDs and calibrated mesh
projection. Reconstruction reference is not perfect truth. The released coordinate
TXT has known scene-dependent scale disagreement: save unmodified TXT residuals;
do not silently rescale it. NEW protocol derives 2D reference from mesh+calibration,
with fixed faces/vertex count over time. Geometric self-visibility is a documented
proxy, not fully annotated external occluder visibility. Ambiguous depth bands
are unscored. Do not mix these scores with old strict-TXT-gate results.
Sixclips and DOT C01/C05 remain development; held-out motion groups predeclared.
Camera views are grouped; if cloth identity across scenes is unavailable, claim
motion generalization only, not independent object generalization.

RoboTAP: public split0 initially; human-assisted points normalized by actual W,H.
Use first8 point IDs visible at frame0 (not failure or motion selected), full
source clip. This matched frame-zero query subset is a CUSTOM partial evaluation,
not the official full first-visible benchmark. Object-only role labels absent;
report mixed points. Pick one camera per conservative trial group; exclude prior
pilot groups plush5 and gear_v2_9 from held-out inference. No tuning on test scores.

VR-Folding: pinned HF revision; public sample fixed cloth vertices/NOCS/faces.
Original RGB is visualization-only and no camera was supplied. Test a clearly
labelled NEW fixed-camera renderer using cloth mesh alone: no claim of original
RGB benchmark, hand-occlusion, real manipulation or independent source scale.
Camera chosen on first-frame bounds only, fixed afterward. Mesh point correspondence
is independent of tracking; visibility comes from the renderer. If additional
source groups cannot be selectively acquired, mark VR statistical scaling blocked
while finishing its smoke and controlled experiments, rather than treating views
or repeated renders as independent garments.

## Inference and measurements

Four existing released methods: AllTracker, CoTracker3 online, TAPNext++, Track-On2.
Native resolution/context/precision recorded. Track-On2 reference attention is
explicit; no compiled-kernel equivalence/speed claim. Shared initial point budget,
GT-free inference except initial query. Full custom query set inference may be
joint; do not label it query-independent official TAPVid comparison.

Smoke: at least one source per dataset and all four methods where data validate.
Record process end-to-end (imports/load, inference, saving), native synchronized
forward where exposed, GPU peak, source frames and points. No overlays in inference
timing. Select run count from measured time with <=2 GPU-hours initial scaling
estimate plus conservative2x margin, and available allocation. Limit full long
clips only by declared source-window prefix before scoring if needed; never silently
truncate a failed/slow method. Prefer full clips and separate smoke prefixes.

Metrics use native working resolution normalized per-axis256: PCK1/2/4/8/16,
delta, AJ only under documented visibility reference, finite EPE + missing rate,
visibility confusion, correct+visible4. Query excluded. GT-valid visible positions
scored even if predictions hidden. GT-defined events, not selected model failures:
occlusion>=3 frames followed by visible>=5; ambiguous breaks events. Windows5/15/30
reported with complete denominators; do not interpolate unknown GT. Motion stratum
is distance from anchor, not speed/true deformation. Stationary baseline included.

Macro means per independent motion/trial group; paired bootstrap95% CI(seed0,
2000 resamples) per DATASET, with point/frame counts descriptive only. Small samples
are exploratory; intervals do not guarantee statistical significance. Two principal
comparisons prespecified: exact vs perturbed initialization, original vs privileged
requery on same post-anchor frames. Evaluate effect-size CI and variability, not
only significance or method rank. Do not pool simulation and real data.

## Visualization

Per-source GT/prediction overlays, source frame IDs and playback FPS separate from
capture FPS. Draw hidden predictions as hollow markers so visibility cannot conceal
coordinate errors. Preserve GT-ambiguous markings. HTML review links all clips,
query initialization snapshots, metrics and source hashes; user notes are qualitative
observations and do not change GT or numeric labels automatically.

## Frozen expansion after smoke (2026-10-13)

Smoke completed12 video-method jobs on C01, VR example asset00068 and one RoboTAP
trial. Warm process-time fits predict6104sec for288 runs (2x margin12207sec), fit
from source lengths and timing only, no scores. Expand30 DOT motions (C01–10dev,
C11–30heldout),32 RoboTAP trial groups (3smoke development,29heldout),10 distinct
VR Trousers assets (2development,8heldout). VR example is separate development.
The exposed original RoboTAP pilot groups plush5/gear_v2_9 are excluded. Selecting
one camera per group prevents camera pseudo-replication. Only split0 is acquired,
not full265-video official RoboTAP. Frame-zero visible8 queries are custom subset.

Initialization controls use TAPNext++ and CoTracker3:188 planned jobs from57heldout
source groups, frozen GT-only selection in controls_plan.json. A source with no
eligible reappearance or moving-control event is recorded as skipped oracle,
while its exact/perturbed pair remains. When oracle selects fewer original points,
run a matched original-query subset baseline and compare SAME IDs/post-anchor
frames; no comparison of singlepoint oracle to an8query baseline as a controlled
effect. Query budget changed only in the explicitly matched oracle pair.

AJ_RD uses the pinned official TAPNext++ source on fully-known-visibility and
finite-GT trajectories only. Track record hidden-duration events, entire tail,
1/4/16/64/256 duration thresholds retained, <= distance convention retained.
Unknown DOT/VR visibility is not converted to hidden. Report eligible point/event
and source denominators; exported frames are the duration unit. This is additional
literature-informed analysis requested during the run, not threshold tuning.

Historical access state before the subsequent dependency/access corrections
(design preserved; not current status): user requests Track-On-R and verifier
comparison. Official checkpoints
and matching DINOv3 Track-On2 acquired; DINOv3 backbone access returns gated401.
Both new inference modes pending licensed backbone. Earlier DINOv2 Track-On2 vs
DINOv3 Track-On-R would conflate backbone and training; matching DINOv3 models
will be needed for a training-effect comparison. No substituted backbone or
new training. User asks reminder at later handoff.

Four-tracker GT-candidate union ceiling is a separate privileged diagnosis, not
learned verifier performance. All-candidate failure and large-displacement coverage
are reported to determine whether verification can help at all.

Statistical interpretation: target meaningful effect5 PCK percentage points on
paired independent-source differences. Report95% bootstrap effect CI; a wide
interval or n<10 is exploratory, not confirmation. A pilot variance-based
sample-size estimate may inform a NEW source batch, not retroactively certify
power for this batch or select until significance. No per-frame significance.

Before control outcomes: two primary contrasts × three source datasets × two
local trackers give a maximum12-comparison family. Retain95% descriptive intervals;
paired primary effects also report Bonferroni-adjusted99.583% bootstrap bounds
(10000resamples,seed0). This is an approximate bootstrap uncertainty safeguard,
not an exact finite-sample test. Oracle reappearance and motion-control events
are separated; motion controls cannot support a re-detection claim. No-event
sources contribute to initialization contrast but not oracle effect. VR short
exported prefixes may contain no eligible event: report this as data coverage,
not method failure. Minimum useful effect remains5percentagepoints. Do not select
more samples until significance; subsequent samples require a new source plan.

Per-event recovery diagnostics additionally record first correct+visible sample
within the contiguous known-visible GT streak, then consecutive correct+visible
samples. Ending at GT-hidden/unknown/clip end is right-censored, not tracker failure.
No recovery has null delay and explicit failed-event count; do not average only
successful delays without recovery fraction. This is exported-frame latency on
known dense events, not capture-time latency or subframe precision. Short export
intervals and assisted annotations limit interpretation.

## VR reference correction and temporal coverage v2

A continuous ray/triangle reference audit replaces pixel-depth visibility bands
for the same10 garment assets. Mesh topology can duplicate the same material node:
5initial raw mesh-ID ambiguity flags were representation duplicates, not observed
annotation mistakes. Reference equivalence requires matching canonical and initial
world coordinates plus consistent complete exported poses within1e-6. Equal NOCS
alone is insufficient. This validation changes reference visibility only; original
v1 query vertex IDs and same-frame coordinates remain frozen. No future vertex
coordinates refine queries or enter inference. Genuine nonincident coplanar contact
remains unknown. Two-sided thin-shell material identity cannot validate surface-side
identity or real external-hand occlusion.

Use all available exports (466frames total, same10assets) rather than32-frame
prefixes (310frames) to increase temporal coverage. The camera is still firstframe
only, RGB prefixes and query coordinates must be identical. Preserve old v1 data
and results as supplementary reference diagnostics. Main dataset macros use only
material-ray-v2, not both versions as additional independent sources. Re-score
frozen v1 predictions against the corrected prefix to isolate visibility-reference
effects; such score changes are not model gains. Full-v2 inference separately
extends temporal input coverage. Native windowed/offline methods can alter earlier
predictions under longer clips.

Motion-control oracle effects are exploratory diagnostics; the maximum12 primary
comparison family covers initialization and eligible reappearance contrasts only.
Do not treat a motion reset as evidence of re-detection. Nonevents remain coverage
limitations, not tracking failures.

2026-10-13 DINOv3 access retry after user added token: authentication succeeded,
but exact ViT-S+ config returned403: account not in model authorization list.
No credentials recorded and no backbone substituted. At that earlier check inference was still pending; the next section corrects
the verifier dependency. Exact-model access has since been authorized.

## Released verifier extension

Source inspection corrects the earlier dependency assumption: verifier uses
CoTracker3 CNN, not DINOv3. Complete verifier checkpoint includes212state tensors
and44CNN tensors. Construction uses the pinned local CoTracker3 architecture
without a redundant pretrained download, followed by strict complete checkpoint
loading and equality validation of every final tensor. All attention is executed
with audited MMCV PyTorch reference backend; no model operation skipped.

Custom candidate pool is the same frozen four models: TAPNext++, DINOv2 Track-On2,
CoTracker3 online and AllTracker. Native full-sequence verifier temporal attention
is bidirectional. Coordinates use learned rankings; visibility is independent
strict >.5 teacher majority. Do not claim this custom pool equals the official
six-teacher benchmark or the single-model Track-On-R student. No future GT enters
ranking. Native temporal context differs from causal teachers.

First run one complete development source per dataset, validate actual finite
outputs/checkpoint operations and measure process time. Freeze72potential sources
before verifier scores. Select balanced deterministic source order from timing
only, with7200seconds process budget and2xforecastmargin. If fewer than all sources
fit, match teacher comparisons to the exact selected subset. New contrasts are
exploratory95% paired source bootstrap, separate from original primary family.
Teacher inference cost is added to verifier cost; cached candidates are not free
at deployment. CNN extraction chunk16 changes memory batching, not the full
sequence supplied to temporal attention. FP32 inference, no quantization/training.

## Execution evidence update (2026-10-13)

Original288baselines+188controls and correctedVR40+36 completed; primary496score
rows/overlays complete. CNNverifier72complete; exactDINOv3S+authorized, public
smoke6 and own6clips×2complete, publicmatching138active. Earlier401/403 records
are retained as failed access attempts, not current licensing state. No model
substitution. [Measured summary](../../../reference/RESEARCH_RESULTS_zh_TW.md)
contains source denominators, paired uncertainty, visibility and negative results.
This evidence update does not change the frozen experiment/GT contract.
