# English slide text — exact deck correspondence

## Slide 01 — Research Progress: Diagnosing Material-Point Tracking Failures

Focus: recover the original material point after deformation and temporary loss.

01  Finer diagnostics

Reviewed six annotated videos by eye.
Added dense recovery labels.
Tested stronger trackers and controlled re-queries.

02  Larger-scale evidence

72 public-GT sources; 57 held out.
Six tracker systems + a custom four-teacher verifier.
12 fresh assets / 96 cue-control runs.

03  Research direction

Identity persistence.
Multiple location hypotheses.
Verified re-detection.
Related work → testable next steps.

## Slide 02 — Our Starting Point: Six Videos, 23 Material-Point Queries

Three rigid controls + three deformable cases; all six are development case studies.

Yellow block / 4 corners

Patterned tray / 4 corners

Rubik’s cube / 3 points

Paper towel / 4 corners

Shirt folding / 6 points

Wiping / 2 corners; query 102

## Slide 03 — Human Review: Failures Also Occur on Rigid Objects

Observation: motion onset and low-contrast matching matter; deformation alone cannot explain failure.

Yellow block: lift onset

Stable while stationary.
After lifting: false-hidden points, drift, and table lock.
CoTracker3: two points stay on the table.
BootsTAPIR: three stay behind.

Patterned tray: mixed outcomes

One visible corner freezes across models.
Another is tracked well.
Occlusion and leaving the frame expose premature hiding and wrong matches.
Initialization is a hypothesis.

Rubik’s cube: contrast case

CoTracker3 and BootsTAPIR look much better.
VGGT + TAPIP3D still hides visible points.
AllTracker loses one upper corner.
Color contrast is not yet causal evidence.

## Slide 04 — Human Review: Deformation Reveals Identity-Specific Failures

A point on the cloth—or a visible point—is not necessarily the original material point.

Paper towel: reappearance

BootsTAPIR tracks the lower corners; several others lock to the table.
Upper corners remain hidden after return.
One prediction attaches to the arm; another recovers only briefly.

Shirt: folds and layers

Shoulder / armpit points become hidden or return to old positions.
CoTracker3 later attaches an armpit query to a different waist fold.
Surface-side identity needs a definition.

Wiping: plausible wrong return

VGGT stays at old coordinates.
CoTracker3 / BootsTAPIR later show a stationary table point.
AllTracker briefly hits the rim, not the queried corner.

## Slide 05 — The Small Problem Inside Deformable Object Tracking

Location may be uncertain; material identity should persist, and reattachment must be verified.

Preserve identity

Keep the original material-point query when its location becomes uncertain.
Do not overwrite identity with an unreliable observation.

Recover location

After occlusion, exit, flip or self-contact: search again.
Allow more than one plausible location.

Verify reattachment

Distinguish the original point from another corner, fold, layer or background patch.
Abstain when evidence is insufficient.

## Slide 06 — Denser Labels: Judge Recovery After the Cloth Moves Again

Visibility recovery alone does not repair the correspondence.

Wiping interval

Visible GT samples

All 8 baselines: PCK4

Frames 138–198

37

0 / 37

Frames 282–306

25

0 / 25

Follow-up labels preserve the original point. Hidden coordinates are still position-scored.
Some models predict visible in the late interval, but their positions remain wrong.

## Slide 07 — Stronger Trackers Help Some Cases, but Not Wiping

A stronger feature backbone is not a universal recovery mechanism.

System

Paper towel

Shirt

Wiping

Cube

TAPNext++

32.91

64.33

2.04

81.32

Track-On2 / DINOv2

34.18

65.11

2.04

94.51

Track-On2 / DINOv3

2.53

70.87

2.04

98.90

Track-On-R

65.82

69.16

2.04

98.90

Sparse PCK4 (%). Per-clip visible denominators: 79 / 642 / 49 / 91.
All six clips are development cases; this is not a general model ranking.

## Slide 08 — Oracle Re-query: The Late Point Is Trackable Once Located

A privileged diagnostic, not automatic recovery and not a pure memory ablation.

Matched evaluation: frames 283–306

AllTracker

CoTracker3

Original query / continued tracking

0 / 24

0 / 24

GT frame-282 query + fresh state

24 / 24

24 / 24

Stationary hold at the restart position

0 / 24

0 / 24

Correct + visible at <4 normalized pixels. Anchor frame 282 is excluded.
GT moves ~285 working pixels; inference continues to 392, but verified GT ends at 306.

## Slide 09 — Hypotheses So Far: What Has Been Tested?

Separate initialization, visibility, candidate generation, and candidate acceptance.

Hypothesis

Verification

Current interpretation

Only an initialization / timeline bug?

GT queries + coordinate audit

Gross mismatch not found on public GT

Only the visibility threshold?

Score hidden coordinates too

Wrong positions persist

No point can be tracked after a flip?

Late GT re-query + moving hold control

Too broad: 24/24 succeeds locally

Repeating updates fixes tracking?

Same-image repeats, paired new assets

No clear average effect

These controls narrow explanations; they do not isolate one universal failure mechanism.

## Slide 10 — Scale with Public GT, While Keeping the Task Honest

72 sources; 57 held out. These are custom subsets, not full official leaderboards.

Source

Dev / held out

GT capability and limitation

DOT mesh sequences

10 / 20

Fixed vertices; geometric visibility proxy

RoboTAP trials

3 / 29

Released 2D / occlusion; mixed object + fixture points

VR material-ray-v2 renders

2 / 8

Two-sided thin-shell material IDs; no robot hands

Same GT / queries within each source. PCK4 is strict error <4 on per-axis 256 normalization.
Report source-macro scores, motion strata, visibility, and source-level uncertainty separately.

## Slide 11 — DOT: Near-Perfect Scores Can Hide an Easy Regime

Best-case demo; DOT here has little diagnostic power for difficult motion or re-detection.

AllTracker / C23

Dataset macro PCK4: 100.00%

Demo: 4296 / 4296

Stationary control: 98.83%

Moving-source n = 1

Best-case held-out selection
GT: green ring; pred: magenta
Hollow pred: model hidden
15 fps review playback
Click video in Slide Show

## Slide 12 — RoboTAP: Good Candidates Exist, but Selection Still Matters

Best-case demo; paired verifier − AllTracker: +1.12 pp, 95% CI [−0.09, 2.72].

Custom4 verifier / rgb2

OFFLINE, four-teacher pool

Dataset PCK4: 95.16%

Moving PCK4: 88.84%

Demo: 1979 / 1979

Best-case held-out selection
GT: green ring; pred: magenta
Hollow pred: model hidden
15 fps review playback
Click video in Slide Show

## Slide 13 — VR Folding: Overall Accuracy Hides Large-Motion Failure

Even the best selected demo fails on its moving points; two-sided material GT is not surface-side GT.

Custom4 / 06016 Trousers

OFFLINE, four-teacher pool

Dataset PCK4: 69.18%

Moving PCK4: 3.72%

Demo: 144 / 193

Demo moving: 0 / 45

Best-case held-out selection
GT: green ring; pred: magenta
Hollow pred: model hidden
15 fps review playback
Click video in Slide Show

## Slide 14 — Candidate Availability and Verification Are Different Bottlenecks

First ask whether a correct candidate exists; only then quantify same-pool selection failures.

Moving source-macro PCK4 (%)

RoboTAP (n=20)

VR (n=8)

AllTracker

86.22

1.71

Custom4 verifier (offline)

88.84

3.72

GT union of the same four candidates

95.14

10.88

GT union is privileged, per-frame, and need not form a coherent trajectory.
The four-candidate pool excludes DINOv3 Track-On2 and Track-On-R.

## Slide 15 — Just Completed: Material Texture × Repeated Updates

Controlled texture improves candidate coverage; repeats alone show no clear mean benefit.

Hypothesis / primary contrast

Effect (pp)

Adjusted 97.5% CI

Texture adds useful identity / matching cues

+10.97

[+5.15, +17.14]

More identical-image updates improve recovery

−0.94

[−5.45, +3.04]

12 fresh assets × uniform / texture × 1 / 3 identical-image updates × 2 causal trackers = 96 runs.
Primary: moving PCK4 of the two-candidate GT union; asset-motion paired bootstrap.

## Slide 16 — Next Experiments I: Locate the Bottleneck Before a New Method

Correct candidates absent → improve generation. Present but rejected / mischosen → investigate verification.

Hypothesis

Matched verification

Decision / status

Correct candidates exist in the expanded pool

CPU: four vs six tracker unions; same IDs / GT

Proposed; use cached predictions first

Coarse features find the point, refinement loses it

DINO patch recall vs refined recall @1/5/20

Proposed; choose search or refinement

Observation density causes failures

Stride 1/2/4; score shared source timestamps

Proposed; separate memory span controls

Status at deck preparation: benchmark, verifier and cue96 completed; the following tests are proposed.
Freeze development settings; use new sources for confirmatory claims.

## Slide 17 — Next Experiments II: Test State, Identity Evidence, and Transfer

Measure wrong reattachment, recovery survival, accepted coverage, and cost—not smoothness alone.

Hypothesis

Controls and falsification

Acceptance criterion

State / template contamination prevents return

Same oracle location: state × template controls

Track 5/15/30 frames after anchor

Material neighbors verify ambiguous candidates

Fixed pool: no / image / material neighbors

Fewer wrong identities at matched coverage

Synthetic cue gains transfer to real cloth

Blind point roles; new cloth scenes + adjudicated GT

Same-point recovery after later motion

All proposed. GT locations / topology are labeled privileged controls.
If a control cannot isolate state from appearance, report the coupling; do not claim memory causality.

## Slide 18 — Related Work Already Addresses Parts of This Problem

Possible gap: material-specific evidence for safe reattachment under folds, flips, and self-contact.

Identity persistence

TAPTRv3: initial feature anchor; visibility-weighted history.
GarmentTracking: canonical / NOCS evidence.
OmniMotion: shared canonical space.

Uncertain locations

GenPT: multiple trajectories with flow matching.
Confidence selection trails GT-oracle selection.
Adding a generative tracker is not itself novel.

Verified re-detection

MFTIQ: independent matching quality.
ReTracker: global matching + memory.
TAPNext++: re-detection evaluation.
Track-On: memory / learned verification.

## Slide 19 — Potential Approach: Identity-Conditioned Hypotheses + Verification

Success: fewer confident wrong reattachments, with useful coverage and sustained recovery.

Persistent identity

Original query + protected history
Material-neighborhood representation

→

Location hypotheses

Conditional flow matching / diffusion
Multiple possible correspondences

→

Accept or retain

Material evidence + calibrated verification
Reject unsupported reattachment

A proposal, not an implemented method. Flow matching here is generative modeling, not optical flow.
Compare Gaussian / mixture / heatmap uncertainty and fixed-pool verification controls.

Proposed evaluation: identity error where GT permits  •  recovery survival  •  coverage–risk  •  runtime

## Slide 20 — Human Review Backup: Yellow Block

Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

Tracker

Preserved human observation

VGGT + TAPIP3D

Stable at rest; visible points become hidden after lift; two drift inward; no later recovery.

CoTracker3 online

Two points drift to the table and stay there; another drifts, becomes hidden, and is lost.

BootsTAPIR

Similar behavior; three points are left on the table.

AllTracker

Human reviewer reports behavior similar to CoTracker3; no separate point counts supplied.

Qualitative review by the original annotator. Semantic point descriptions are not all mapped to point IDs.

## Slide 21 — Human Review Backup: Patterned Tray

Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

Tracker

Preserved human observation

VGGT + TAPIP3D

Partial occlusion tracking, then loss; one visible point freezes / hides, another tracks well.

CoTracker3 online

Occluded point switches; exit-bound point locks to the table; one visible point freezes.

BootsTAPIR

Tracks the exit-bound point until exit; prolonged occlusion loses a point; one visible point freezes.

AllTracker

Prolonged occlusion loses a point; premature hiding on exit; one visible point freezes.

Qualitative review by the original annotator. Semantic point descriptions are not all mapped to point IDs.

## Slide 22 — Human Review Backup: Rubik’s Cube

Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

Tracker

Preserved human observation

VGGT + TAPIP3D

Premature hiding before occlusion; all hidden during lift; center returns; lower point remains stale.

CoTracker3 online

Human reviewer: largely accurate, with some upper-right localization error.

BootsTAPIR

Human reviewer: very good; the original “95%” was subjective, not a computed metric.

AllTracker

Center / other points mostly good; upper-right falsely hidden for the remainder.

Qualitative review by the original annotator. Semantic point descriptions are not all mapped to point IDs.

## Slide 23 — Human Review Backup: ALOHA Paper Towel

Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

Tracker

Preserved human observation

VGGT + TAPIP3D

Lower points lock to table; an upper point stays hidden after return and later attaches to the arm.

CoTracker3 online

Lower points lock to table; upper points remain hidden after lowering.

BootsTAPIR

Lower corners succeed; upper corners show premature hiding and occlusion loss.

AllTracker

Lower-left succeeds; other points hide / drift; upper-right briefly returns and is lost again.

Qualitative review by the original annotator. Semantic point descriptions are not all mapped to point IDs.

## Slide 24 — Human Review Backup: Shirt Folding

Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

Tracker

Preserved human observation

VGGT + TAPIP3D

Initial movement followed; folding leaves shoulder / armpit predictions at old positions; strong fold fails.

CoTracker3 online

Most fold points hide; later an armpit query reappears at a different waist fold.

BootsTAPIR

All six queries become hidden after side folding and remain so.

AllTracker

Similar to CoTracker3, but without the final wrong-point return.

Qualitative review by the original annotator. Semantic point descriptions are not all mapped to point IDs.

## Slide 25 — Human Review Backup: Table Wiping

Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.

Tracker

Preserved human observation

VGGT + TAPIP3D

Flipping starts a permanent old-position lock.

CoTracker3 online

Hidden after flip; one later returns at the old table position and stays there.

BootsTAPIR

Same qualitative pattern as CoTracker3: hidden / wrong table reappearance.

AllTracker

Almost always hidden; one transient rim prediction is not the queried corner.

Qualitative review by the original annotator. Semantic point descriptions are not all mapped to point IDs.

## Slide 26 — Backup: Full Six-Clip Stronger-Baseline Results

Original human observations and computed scores answer different questions.

System

Paper

Shirt

Wipe

Block

Tray

Cube

TAPNext++

32.91

64.33

2.04

91.74

55.73

81.32

Track-On2 / v2

34.18

65.11

2.04

58.72

48.85

94.51

Track-On2 / v3

2.53

70.87

2.04

67.89

51.91

98.90

Track-On-R

65.82

69.16

2.04

77.98

66.41

98.90

Sparse PCK4 (%); denominators: 79 / 642 / 49 / 109 / 131 / 91.
Do not pool these development clips as independent evidence for a universal ranking.
