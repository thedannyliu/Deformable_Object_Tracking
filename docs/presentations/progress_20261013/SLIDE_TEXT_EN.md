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

## Slide 07 — Eight Trackers: Gains on Paper, Persistent Wiping Failure

A stronger feature backbone is not a universal recovery mechanism.

System

Paper towel

Shirt

Wiping

Cube

VGGT + TAPIP3D

5.06

54.21

2.04

67.03

CoTracker3 online

13.92

66.67

4.08

85.71

BootsTAPIR

55.70

54.98

2.04

93.41

AllTracker

32.91

65.42

4.08

79.12

TAPNext++

32.91

64.33

2.04

81.32

Track-On2 DINOv2

34.18

65.11

2.04

94.51

Track-On2 DINOv3

2.53

70.87

2.04

98.90

Track-On-R

65.82

69.16

2.04

98.90

Sparse PCK4 (%); visible n = 79 / 642 / 49 / 91. All six clips are development.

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

PCK4 100.00 [100.00, 100.00]; n=20

Demo: 4296 / 4296

Stationary control: 98.83%

Moving-source n = 1

Best-case; full-source scores
Scores (%); 95% source CI
GT green / prediction magenta
Hollow = model hidden
15 fps; click to play

## Slide 12 — RoboTAP: Good Candidates Exist, but Selection Still Matters

Best-case demo; paired verifier − AllTracker: +1.12 pp, 95% CI [−0.09, 2.72].

Custom4 (offline) / rgb2

PCK4 95.16 [92.05, 97.80]

Correct+visible 92.47; n=29

Moving 88.84 [83.20, 93.94]

AJ_RD 55.19; n=23

Demo: 1979 / 1979; moving n=20

Best-case; full-source scores
Scores (%); 95% source CI
GT green / prediction magenta
Hollow = model hidden
15 fps; click to play

## Slide 13 — VR Folding: Overall Accuracy Hides Large-Motion Failure

Even the best selected demo fails on its moving points; two-sided material GT is not surface-side GT.

Custom4 (offline) / 06016

PCK4 69.18 [65.74, 72.11]; n=8

Correct+visible 55.87

Moving 3.72 [1.67, 5.93]

Demo: 144 / 193

Demo moving: 0 / 45

Best-case; full-source scores
Scores (%); 95% source CI
GT green / prediction magenta
Hollow = model hidden
15 fps; click to play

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

12 fresh assets × 4 matched conditions × 2 causal trackers = 96 runs.
Moving GT union: uniform 13.50% → texture 24.47%; paired effect +10.97 pp.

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

## Slide 26 — Full Six-Clip Results: All Eight Trackers

Original human observations and computed scores answer different questions.

System

Paper

Shirt

Wipe

Block

Tray

Cube

VGGT + TAPIP3D

5.06

54.21

2.04

61.47

50.38

67.03

CoTracker3 online

13.92

66.67

4.08

62.39

50.38

85.71

BootsTAPIR

55.70

54.98

2.04

60.55

64.12

93.41

AllTracker

32.91

65.42

4.08

62.39

45.80

79.12

TAPNext++

32.91

64.33

2.04

91.74

55.73

81.32

Track-On2 DINOv2

34.18

65.11

2.04

58.72

48.85

94.51

Track-On2 DINOv3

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

Sparse PCK4 (%); visible n = 79 / 642 / 49 / 109 / 131 / 91. Development only.

## Slide 27 — Quantitative Backup: DOT

Source-macro, custom held-out subsets. Custom4 is offline; missing / hidden positions remain scored.

System

PCK4

Correct+vis

Moving

AJ_RD

AllTracker

100.00

100.00

100.00

N/A

CoTracker3 online

100.00

99.99

100.00

N/A

TAPNext++

99.98

99.97

100.00

N/A

Track-On2 DINOv2

99.69

99.52

100.00

N/A

Track-On2 DINOv3

99.82

99.76

100.00

N/A

Track-On-R

99.96

99.88

100.00

N/A

Verifier custom4

100.00

100.00

100.00

N/A

Values (%): overall n=20; moving n=1; AJ_RD n=N/A. Full 95% CIs in notes.

## Slide 28 — Quantitative Backup: RoboTAP

Source-macro, custom held-out subsets. Custom4 is offline; missing / hidden positions remain scored.

System

PCK4

Correct+vis

Moving

AJ_RD

AllTracker

94.04

92.98

86.22

59.89

CoTracker3 online

92.93

91.25

81.64

52.33

TAPNext++

86.86

86.14

55.76

41.93

Track-On2 DINOv2

88.23

86.25

75.57

40.84

Track-On2 DINOv3

87.31

85.54

65.60

32.95

Track-On-R

92.67

91.93

78.15

48.03

Verifier custom4

95.16

92.47

88.84

55.19

Values (%): overall n=29; moving n=20; AJ_RD n=23. Full 95% CIs in notes.

## Slide 29 — Quantitative Backup: VR material-ray-v2

Source-macro, custom held-out subsets. Custom4 is offline; missing / hidden positions remain scored.

System

PCK4

Correct+vis

Moving

AJ_RD

AllTracker

64.28

56.29

1.71

2.81

CoTracker3 online

65.51

63.78

0.49

11.66

TAPNext++

65.52

55.19

4.47

4.75

Track-On2 DINOv2

64.21

51.85

5.31

4.13

Track-On2 DINOv3

62.30

52.04

4.13

2.11

Track-On-R

66.19

60.77

1.43

8.51

Verifier custom4

69.18

55.87

3.72

1.42

Values (%): overall n=8; moving n=8; AJ_RD n=8. Full 95% CIs in notes.

## Slide 30 — Quantitative Backup: Four Material-Cue Conditions

Texture changes synthetic appearance cues; repeats add updates, not physical observations.

Condition

TAPNext++

Track-On-R

GT union (2)

uniform

5.60

9.53

13.50

texture

13.18

16.68

24.47

uniform_hold3

0.74

12.10

12.56

texture_hold3

1.68

12.95

13.65

Moving PCK4 (%); 12 fresh assets / condition. Last-copy predictions scored on original timestamps.
Condition means are secondary descriptions; paired primary contrasts retain adjusted 97.5% CIs.

## Slide 31 — Quantitative Backup: Paired Effects and Uncertainty

A CI crossing zero does not establish a consistent average improvement.

Dataset

Paired comparison

PCK4 difference [95% CI]

RoboTAP

Track-On-R minus DINOv3-2

+5.36 [+2.98, +8.24]

RoboTAP

DINOv3-2 minus DINOv2-2

-0.92 [-2.86, +1.21]

VR

Track-On-R minus DINOv3-2

+3.88 [+1.68, +6.03]

VR

DINOv3-2 minus DINOv2-2

-1.90 [-5.28, +1.63]

RoboTAP

Custom4 − AllTracker

+1.12 [-0.09, +2.72]

VR

Custom4 − AllTracker

+4.91 [+2.84, +7.26]

Differences in percentage points; source-paired descriptive bootstrap: RoboTAP n=29, VR n=8.
Released systems differ in task-trained checkpoints; these are not encoder-only causal estimates.
