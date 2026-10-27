## 01

WEEKLY PROGRESS

Tracking Under Occlusion

Weekly progress: six-video tracking audit and IWS state-memory diagnostics

27 OCT 2026  |  MATERIAL-POINT TRACKING

01

Track the same physical point.

Six-video audit

>

IWS diagnostics

>

Causal memory tests

Completed evidence only. New experiments will be added after validation.

## 02

WEEKLY PROGRESS

Six videos, twelve primary settings

PCK@4 (%) | Three deformable clips, three rigid clips | Equal video weighting

27 OCT 2026  |  MATERIAL-POINT TRACKING

02

Model | Access | Paper | Shirt | Wipe | Block | Tray | Cube | Macro

Chat UI GPT 6 high | Chat | 84.81 | 51.71 | 2.04 | 66.97 | 92.37 | 98.90 | 66.13

TAPTRv3 R18 | Causal | 81.01 | 65.58 | 2.04 | 100.00 | 71.76 | 100.00 | 70.06

SPOT | Causal | 30.38 | 35.20 | 2.04 | 63.30 | 46.56 | 73.63 | 41.85

MFTIQ RAFT | Causal | 3.80 | 62.15 | 2.04 | 57.80 | 34.35 | 68.13 | 38.04

TAPNext++ | Causal | 32.91 | 64.33 | 2.04 | 91.74 | 55.73 | 81.32 | 54.68

Track-On2 / DINOv2 | Causal | 34.18 | 65.11 | 2.04 | 58.72 | 48.85 | 94.51 | 50.57

Track-On2 / DINOv3 | Causal | 2.53 | 70.87 | 2.04 | 67.89 | 51.91 | 98.90 | 49.02

Track-On-R | Causal | 65.82 | 69.16 | 2.04 | 77.98 | 66.41 | 98.90 | 63.39

CoTracker3 online | Win16 | 13.92 | 66.67 | 4.08 | 62.39 | 50.38 | 85.71 | 47.19

AllTracker | Win16 | 32.91 | 65.42 | 4.08 | 62.39 | 45.80 | 79.12 | 48.29

BootsTAPIR | Offline | 55.70 | 54.98 | 2.04 | 60.55 | 64.12 | 93.41 | 55.13

VGGT + TAPIP3D (cont.) | Offline | 5.06 | 54.21 | 2.04 | 61.47 | 50.38 | 67.03 | 40.03

Different temporal access and input sampling: descriptive comparison, not a controlled ranking.

## 03

WEEKLY PROGRESS

Sampling, support, and incomplete settings

All additional completed conditions remain visible; missing runs are N/A

27 OCT 2026  |  MATERIAL-POINT TRACKING

03

Model | Condition | Paper | Shirt | Wipe | Block | Tray | Cube | Macro

TAPTRv3 R18 | Sparse | 55.70 | 68.85 | 2.04 | 100.00 | 71.76 | 100.00 | 66.39

SPOT | Sparse | 2.53 | 64.95 | 6.12 | 62.39 | 48.85 | 76.92 | 43.63

MFTIQ RAFT | Sparse | 3.80 | 61.99 | 2.04 | 48.62 | 35.88 | 60.44 | 35.46

VGGT + TAPIP3D prog. | Native | 3.80 | 29.13 | 2.04 | 48.62 | 37.40 | 50.55 | 28.59

DINO64 + TAPIP3D | Support | 5.06 | 28.19 | 2.04 | 49.54 | 37.40 | 57.14 | 29.90

Uniform64 + TAPIP3D | Support | 5.06 | 29.13 | 2.04 | 49.54 | 37.40 | 52.75 | 29.32

CoTracker3 offline | Partial | 8.86 | N/A | N/A | N/A | N/A | N/A | N/A

ReTracker full/light | Unavail. | N/A | N/A | N/A | N/A | N/A | N/A | N/A

Sparse schedules match sampled images, not Chat batch lookahead. Support controls add 64 queries.

## 04

MODEL VISUAL REVIEW

Chat UI GPT 6 high

Sparse batches, up to 6 targets; batch lookahead | Fixed GT-review scenes; click a video to play

27 OCT 2026  |  MATERIAL-POINT TRACKING

04

Paper

PCK@4  84.81%

Shirt

PCK@4  51.71%

Tray

PCK@4  92.37%

Six-video macro: 66.13% | Green ring: GT; pink +: predicted visible; gray x: predicted hidden.

## 05

MODEL VISUAL REVIEW

TAPTRv3 R18

All frames; causal streaming | Fixed GT-review scenes; click a video to play

27 OCT 2026  |  MATERIAL-POINT TRACKING

05

Paper

PCK@4  81.01%

Shirt

PCK@4  65.58%

Tray

PCK@4  71.76%

Six-video macro: 70.06% | Green ring: GT; pink +: predicted visible; gray x: predicted hidden.

## 06

MODEL VISUAL REVIEW

Track-On-R

All frames; causal recurrence | Fixed GT-review scenes; click a video to play

27 OCT 2026  |  MATERIAL-POINT TRACKING

06

Paper

PCK@4  65.82%

Shirt

PCK@4  69.16%

Tray

PCK@4  66.41%

Six-video macro: 63.39% | Green ring: GT; pink +: predicted visible; gray x: predicted hidden.

## 07

MODEL VISUAL REVIEW

TAPNext++

All frames; causal recurrence | Fixed GT-review scenes; click a video to play

27 OCT 2026  |  MATERIAL-POINT TRACKING

07

Paper

PCK@4  32.91%

Shirt

PCK@4  64.33%

Tray

PCK@4  55.73%

Six-video macro: 54.68% | Green ring: GT; pink +: predicted visible; gray x: predicted hidden.

## 08

MODEL VISUAL REVIEW

BootsTAPIR

All frames; offline future access | Fixed GT-review scenes; click a video to play

27 OCT 2026  |  MATERIAL-POINT TRACKING

08

Paper

PCK@4  55.70%

Shirt

PCK@4  54.98%

Tray

PCK@4  64.12%

Six-video macro: 55.13% | Green ring: GT; pink +: predicted visible; gray x: predicted hidden.

## 09

WEEKLY PROGRESS

Wiping remains a shared failure case

Sparse reference: 49 valid visible-position samples after the query

27 OCT 2026  |  MATERIAL-POINT TRACKING

09

A shared failure
motivates a
controlled diagnosis.

Sparse labels cannot determine precise recovery latency. Material identity still requires adjudication.

## 10

WEEKLY PROGRESS

What does IWS predict?

An action-conditioned latent dynamics model with a sliding history

27 OCT 2026  |  MATERIAL-POINT TRACKING

10

RGB

Encoder

Latent history

Dynamics

Decoder

>

>

>

>

Actions

Predicted RGB

Feed the next latent back into history.

The model predicts images. Material-point coordinates require a separately trained state readout.

## 11

WEEKLY PROGRESS

Released IWS in its original domain

Complete released checkpoints | Actual frame0 initializes the model; displayed frames32–95 are generated

27 OCT 2026  |  MATERIAL-POINT TRACKING

11

Rope

PushT

Recorded robot FK conditioning. These examples have no independent material-point 3D GT.

## 12

WEEKLY PROGRESS

Two domains, two distinct evidence paths

Official-domain checks and controlled physical-GT experiments answer different questions

27 OCT 2026  |  MATERIAL-POINT TRACKING

12

Released pretrained IWS

E0 execution checks  →  E1 history  →  E2 observation protocols

Separate simulation-trained IWS

E3 physical GT  →  E4 readout  →  E5 interventions  →  E6 memory candidates

Simulation dynamics were trained from scratch; baseline visual competence did not pass review.

## 13

WEEKLY PROGRESS

More context improves released-model prediction

E1: five development sources per task; three paired sampling seeds

27 OCT 2026  |  MATERIAL-POINT TRACKING

13

Joint image/action context changes; memory capacity remains untested.

## 14

WEEKLY PROGRESS

Masking outputs is different from changing history

E2: display/observation controls | Later simulation: conditional native forecasts

27 OCT 2026  |  MATERIAL-POINT TRACKING

14

P0  Output only

Generated latent stays intact

P1  Observe after prediction

Actual or masked RGB updates history

P2  Sim forecast

Generated state + announced mask bit

P0 changed no latents in the checked16-step control. P1 scores before injecting the current observation.

## 15

WEEKLY PROGRESS

State readout did not beat simple controls

E4 / H1 | Positive values mean the generated-bank probe is worse

27 OCT 2026  |  MATERIAL-POINT TRACKING

15

Reliable negative evidence for these checkpoints and readouts.

100 sources/kind; training seeds averaged within source;95% source bootstrap CI; Holm p≈0.0002.

## 16

WEEKLY PROGRESS

No semantic rescue from history interventions

E5 | Forty paired worlds per kind; L40; displayed error after the mask ends

27 OCT 2026  |  MATERIAL-POINT TRACKING

16

Correct and wrong anchors behave similarly. Current baseline failure limits semantic-memory interpretation.

## 17

WEEKLY PROGRESS

Rope: separate reconstruction from forecasting

Same checkpoint and source | L0 | AE and one-step receive privileged observations

27 OCT 2026  |  MATERIAL-POINT TRACKING

17

GT → AE → One-step → Open-loop. Fix basic dynamics before attributing failure to memory.

## 18

WEEKLY PROGRESS

Rigid: separate reconstruction from forecasting

Same checkpoint and source | L0 | AE and one-step receive privileged observations

27 OCT 2026  |  MATERIAL-POINT TRACKING

18

GT → AE → One-step → Open-loop. Fix basic dynamics before attributing failure to memory.

## 19

WEEKLY PROGRESS

What the evidence supports

Keep execution evidence, negative results and causal claims separate

27 OCT 2026  |  MATERIAL-POINT TRACKING

19

Verified

Released-model execution
History affects RGB prediction
Audited negative readout results

Limited

Weak simulation interaction
Clean rollout failure
Readout/representation confounds

Not established

Memory-capacity bottleneck
Natural-occlusion recovery
Structured-memory improvement

## 20

WEEKLY PROGRESS

Next: natural occlusion and causal memory tests

Planned: visible history → natural occlusion → hidden state → reappearance

27 OCT 2026  |  MATERIAL-POINT TRACKING

20

A  History ablation

Full / short / corrupted
Persistent pre-occlusion anchor

B  Matched folds

Same current view + actions
Different hidden cloth state

C  Structured memory

Global recurrence vs point state
Matched labels and compute

Prerequisite: meaningful GT interaction and a competent clean baseline. New results are not included yet.

## 21

TECHNICAL APPENDIX

A1  Reference and metric definitions

Sparse 2D development audit; immutable material-point queries

27 OCT 2026  |  MATERIAL-POINT TRACKING

21

Clip | Paper | Shirt | Wipe | Block | Tray | Cube

Visible positions | 79 | 642 | 49 | 109 | 131 | 91

PCK@4: strict distance <4 after per-axis 256 scaling.

δ avg: mean PCK at 1/2/4/8/16; AJ also scores visibility.

GT-visible positions count even when prediction says hidden.

## 22

TECHNICAL APPENDIX

A2  All complete settings: complementary metrics

Six-video equal-weight macro (%) | Numeric table

27 OCT 2026  |  MATERIAL-POINT TRACKING

22

Setting | PCK@4 | δ avg | AJ | Visibility | Missing

Chat UI GPT 6 high | 66.13 | 64.04 | 52.92 | 85.77 | 0.00

TAPTRv3 R18 | 70.06 | 64.67 | 51.65 | 79.18 | 0.00

SPOT | 41.85 | 42.68 | 28.87 | 65.40 | 0.00

MFTIQ RAFT | 38.04 | 38.55 | 26.46 | 67.48 | 0.00

TAPNext++ | 54.68 | 51.94 | 36.84 | 84.85 | 0.00

Track-On2 / DINOv2 | 50.57 | 47.05 | 30.56 | 72.21 | 0.00

Track-On2 / DINOv3 | 49.02 | 47.59 | 35.71 | 76.83 | 0.00

Track-On-R | 63.39 | 58.00 | 45.79 | 80.75 | 0.00

CoTracker3 online | 47.19 | 48.55 | 36.07 | 74.55 | 0.00

AllTracker | 48.29 | 48.73 | 36.56 | 61.92 | 0.00

BootsTAPIR | 55.13 | 48.70 | 35.24 | 72.02 | 0.00

VGGT + TAPIP3D (cont.) | 40.03 | 40.39 | 25.01 | 70.41 | 0.00

TAPTRv3 R18 / sparse | 66.39 | 61.09 | 47.34 | 78.85 | 0.00

SPOT / sparse | 43.63 | 44.18 | 30.13 | 66.58 | 0.00

MFTIQ RAFT / sparse | 35.46 | 36.26 | 23.81 | 62.78 | 0.00

VGGT + TAPIP3D prog. | 28.59 | 30.57 | 17.49 | 57.51 | 0.00

DINO64 + TAPIP3D | 29.90 | 31.67 | 18.79 | 55.63 | 0.00

Uniform64 + TAPIP3D | 29.32 | 30.06 | 17.82 | 53.22 | 0.00

N/A and partial settings remain on slide 3. All predictions are finite here; finite does not mean correct.

## 23

TECHNICAL APPENDIX

A3  Temporal access is part of the condition

Input schedules and future-image access differ

27 OCT 2026  |  MATERIAL-POINT TRACKING

23

Condition | Information available

Chat UI | Sparse targets; up to 6 per batch; batch lookahead

Native causal | All observed frames; no later RGB

Window16 / step8 | Window lookahead

Offline | Full-sequence future RGB

Chat-sparse control | Same image sampling; causal update order

## 24

TECHNICAL APPENDIX

A4  IWS settings and reference access

Released checks and separate simulation training are not pooled

27 OCT 2026  |  MATERIAL-POINT TRACKING

24

Item | Registered setting

Released replay | Full official checkpoints; math SDPA audit

Simulation codec | Released rope warmstart + 500 adaptation updates

Simulation dynamics | Scratch; 3000 updates; 10-frame clips; 600 sources/kind

State reference | 8 fixed geometry/local-coordinate material points

Native forecast | Observed prefix 0–31; generated 32–95

Synthetic masking | ROI [8:120]²; known seventh action bit

## 25

TECHNICAL APPENDIX

A5  Readout and intervention result scope

Normalized clipped 3D EPE; lower is better

27 OCT 2026  |  MATERIAL-POINT TRACKING

25

H1 bank−selected control | Mean difference | 95% source CI

Rigid | +0.424192 | [+0.407310,+0.440533]

Rope | +0.198218 | [+0.195325,+0.201193]

100 independent sources/kind; 3 training seeds averaged within source.

10,000 bootstrap/sign-permutation draws; Holm adjustment across 2 tests.

E5: 40 pairs/kind; negative rescue remains checkpoint-specific.

## 26

TECHNICAL APPENDIX

A6  Memory candidates: fits and measured cost

Completed fits and engineering cost; no complete-cohort improvement claim

27 OCT 2026  |  MATERIAL-POINT TRACKING

26

Method | Rope: 64 frames (s) | Rigid: 64 frames (s) | Peak allocated (GiB)

Native + probe | 3.964 | 3.986 | 0.610

FF control | 4.104 | 4.096 | 0.616

Global GRU | 4.144 | 4.002 | 0.615

Material slots | 4.153 | 4.057 | 0.616

18/18 modules trained; full evaluation unfinished. One source/kind, 3 timing repeats, H200; decoder dominates.

## 27

IWS Web Demo — PushT Failure Cases

27 OCT 2026  |  MATERIAL-POINT TRACKING

27

## 28

IWS Web Demo — Rope Routing Failure Cases

27 OCT 2026  |  MATERIAL-POINT TRACKING

28
