# Research protocol and scaling plan

Status: proposed next phase, 2026-10-12. No new GPU experiments or training were
performed during repository reorganization.

## Evidence contract

Every claim links to a source, protocol, denominator and artifact. Classify it as
measured, human-observed, literature-reported, hypothesized or proposed. Human
ratings in the six-video review are not accuracy percentages. Preserve failures
and negative interventions alongside successful runs.

Track physical material identity. Define whether queries identify a particular
surface side, a through-thickness material location, or a semantic landmark.
Annotate visible, occluded, out-of-frame and ambiguous separately where the data
allow; retain the existing scorer's exact mapping. Never relabel ambiguous frames
as hidden merely to simplify a metric. Adjudication is blinded to model outputs.

## Stage 1 — establish the failure mechanism

Freeze the existing six clips as development diagnostics. Audit source frames,
query hashes, pixel-center transforms, raw arrays and rendered timestamps. Check
the tray stationary corner, towel lower corners and frame-102 wiping start first.
Distinguish stationary predictions from hidden coordinates suppressed by the UI.
Record input stride and online update/window boundaries, not just video FPS.

Add a second annotator and denser labels around motion onset, hand contact,
occlusion, layer flips and reappearance. Retain original v0; save adjudicated v1
separately with changed rows and reasons. Mark uncertain identity rather than
inventing a trajectory through hidden intervals.

## Stage 2 — controlled hypotheses

| ID | Test | Matched controls | Primary outcome |
|---|---|---|---|
| H1 | Background-lock is sensitive to query placement | Original and prespecified small query perturbations; exact coordinate transforms | Post-motion material-point error, background attachment rate |
| H2 | Low/repeated texture increases identity ambiguity | Same motion/camera/geometry with solid, repeated, unique textures; fixed material UV | Identity-preserving PCK and switches |
| H3 | Sampling/window seams contribute to failure | Same evaluated source timestamps; stride 1/2/4 and declared context | Error and failure events vs seams; not just playback smoothness |
| H4 | Memory + material graph aid reappearance | B0 baseline, B1 graph, B2 appearance memory, B3 both; equal-budget smoothing | Reappearance identity, error, recovery time with dense GT |

For each experiment write the expected result and falsifier before launching.
Choose thresholds on development data, freeze them before held-out evaluation.
An initialization oracle, GT mask or GT graph is a separately labelled privileged
control, never mixed into a deployable method's score.

## Stage 3 — scaling and evaluation

Build a source-level manifest before adding videos. Include object/material,
texture, action, camera, motion speed, size in pixels, occlusion, contact,
deformation, source/license, annotation version and identity observability.
Split by original source/object where feasible; adjacent clips and camera views
are not independent test examples. Broader object families need explicit revised
priors (tearing changes topology; elastic volumes can change local distances).

2D: keep `sparse-tapvid-first-v1` comparable: δ average over 1/2/4/8/16 pixels in
256-normalized coordinates; AJ as complementary visibility-position metric.
Score post-query visible GT positions even if predictions are hidden; missing
predictions fail. Do not interpolate sparse GT. Report denominators, per-clip and
clip-macro scores, visibility confusion, missing rate and finite coverage.

3D: use independent material reference with declared coordinates and units;
report EPE and PCK with missing predictions as failures. A finite-intersection
table is a secondary coverage diagnostic. Depth estimates, projected 2D accuracy,
surface distance and edge preservation do not establish material accuracy.

Occlusion: distinguish visibility classification, hidden localization and
identity-preserving reappearance. Recovery latency requires dense event bounds;
the current sparse six-clip transitions cannot supply it. Human-unidentifiable
points remain unknown, not convenient successes or failures.

Compute: record hardware, software/commit, checkpoint hash, precision, resolution,
point count, temporal context, seeds, model-load and preprocessing scope, warmup,
synchronized core time, end-to-end time and peak memory. Repeat stochastic runs.
Report uncertainty at scene/source level; repeats do not increase the number of
independent scenes. Current six clips and DOT C01/C05 are development evidence,
not a universal leaderboard or confirmatory significance claim.

## Decision gates

Advance only after implementation parity and data alignment pass. Require
material identity/accuracy gains at declared coverage, with rigid regressions
and costs reported. An improvement only in geometry, smoothing or filtered
coverage fails the material-tracking goal. A negative outcome is publishable
evidence when the protocol and scope are clear.

Only after tracking gains are established, fix a downstream policy/world model
and change its tracking input or supervision in a paired intervention. Measure
task success and failure sensitivity separately. A new graph idea or improvement
to μ₀ is not established by the current repository.
