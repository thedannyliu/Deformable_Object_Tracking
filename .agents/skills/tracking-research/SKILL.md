---
name: tracking-research
description: Design, reproduce, or review this project's material-point tracking experiments, including query timelines, visibility, depth lifting, occlusion recovery, and controlled ablations. Use for Deformable Object Tracking research work.
---

# Tracking research

Read `runbook/index.md` and the task's stream. Use
`reference/PROJECT_REFERENCE.md` to locate the applicable protocol; read
`reference/RESEARCH_PROTOCOL.md` for new experiments.

For an experiment, make the hypothesis, control, independent source unit, held-out
split and failure criterion explicit. Fix query IDs and source frames before
inference. For this pilot, wiping starts at frame 102; preceding predictions must
not become scored trajectories. Inspect pixel-center and resize conventions.

Check actual executed model operations, not merely finite outputs. Historical
SpatialTracker FP32 results with skipped attention are invalid; use the corrected
RNG-preserving adapter and cite its audit record.

Assess localization, visibility and material identity independently. A point on
the cloth may have switched layers or corners. Keep ambiguous GT out of scored
denominators; missing predictions on valid GT remain failures. Sparse events
cannot provide recovery latency. Depth lifting does not create independent 3D GT.

Use matched query/support budgets, temporal context, geometry and evaluation
timestamps. Label GT-based inputs as oracle controls. Measure coverage with error;
report timing scope and precision. Group related clips/cameras by source when
estimating uncertainty. Do not count frames as independent trials.

Append commands, actual jobs, hashes, results, failed attempts and next action to
the stream. Promote stable results to a dated evidence package, distinguishing
observations from hypotheses. Never claim downstream manipulation gains without
a direct controlled intervention.
