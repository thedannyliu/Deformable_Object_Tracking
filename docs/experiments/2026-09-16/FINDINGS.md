# First-batch findings and next decisions

No training was performed. The executed batch contains 12 existing-clip lifting runs, 15 official TrackDeform3D CPU runs, a 20-clip LSFOdyssey pilot, eight sensor object/frame-rate settings with three neural trackers, and one 120-frame DOT material-reference diagnostic. See `RESULTS.md` for measurements and `EXPERIMENT_LOG.md` for failures, corrections and protocol changes.

## What the evidence supports

1. **Geometry preprocessing deserves an intervention before new training.** On LSFOdyssey, the equal-video fraction of visible GT points within 5% of trajectory depth drops from 94.4% with native nearest sampling to 60.4% with the current resized/bilinear sampling. Reference-depth TAPIP3D does not improve 2D tracking in this protocol. This is not a perfect-geometry test, and the remaining gap cannot be attributed entirely to correspondence.
2. **Good 2D coordinates do not automatically give reliable 3D traces.** Keeping the same AllTracker outputs on the native-rate T-shirt sample, native sensor-depth lifting reduces mean framewise edge RMSE from 100.4 to 34.7 mm, but only 86.0% of nodes have valid depth. The original resized-depth result remains in the report. This post hoc diagnostic changes geometry only; edge error is still not independent material accuracy.
3. **TrackDeform3D reproduces useful shape constraints, with material-identity questions still open.** CPU core throughput is approximately 1.88 FPS for fabric and 0.96 FPS for T-shirt in this configuration. At matched timestamps, T-shirt edge RMSE increases from 1.95 to 7.69 mm with nominal input rate reduced from 30 to 5 FPS. Native FPS labels follow the official driver, not verified capture timestamps. Neural inference throughput uses a different device and input resolution; it is not a controlled CPU/GPU architecture comparison.
4. **Corner identity is a specific, testable failure candidate.** In DOT C01, corner material EPE jumps from nearly zero at initialization to 7.20 PLY units on the first update. Mean errors over the sequence are 7.65 for corners and 0.74 for interior points. The input geometry is reference-derived, metric units are unverified, and this is one case. Check initialization and subsequent geometric-corner definitions before calling it long-horizon drift.

The T-shirt EE ablation is a no-op in the executed upstream path: geometric corner anchors are used directly. Its identical outputs cannot establish that an active EE constraint is unnecessary. Fabric outputs do respond to EE removal.

## Proposed next experiments, not executed in this batch

| Question | Small inference-only intervention | Evidence required |
|---|---|---|
| Does depth resampling explain TAPIP3D's loss? | Freeze RGB, cameras, query IDs and checkpoint; compare the current depth preprocessing against a boundary-preserving alternative. Separately control first-frame 3D initialization. | Better depth/track consistency plus improved independent 2D/3D trajectory scores; report all points and coverage. |
| Do geometric corner updates change material identity? | On calibrated DOT sequences, compare official corner re-detection with a version preserving the initialized point definition. Keep all other constraints fixed. | Lower fixed-material EPE beyond the first update, without merely worsening shape fit or freezing all motion. |
| Does frequency affect material accuracy as well as shape? | Repeat DOT at frame strides 1/2/3/6 with the same material binding and common source timestamps. | Material EPE and finite coverage versus stride; do not invent physical FPS while source timestamps remain unverified. |

First extend the DOT calibration/coordinate audit to additional valid scenes. Keep the current C01 and LSFOdyssey pilot as development evidence; use genuinely independent scenes for a final claim. The existing 3 + 3 real clips remain useful 2D evidence and qualitative 3D diagnostics, but adding estimated depth does not create a 3D accuracy benchmark.

The most defensible method direction is to preserve reliable appearance correspondence while handling depth boundaries and persistent material identity. The current results motivate that direction; they do not yet establish novelty or improved forecasting supervision.
