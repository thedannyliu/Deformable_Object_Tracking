# Phase-two findings

P0–P3 are complete without training: 120 depth-condition inference runs on the same 20 LSFOdyssey clips, 20 DOT graph-tracker runs and 24 DOT neural-tracker runs. Two additional replays on a healthy GPU matched the earlier outputs exactly after a hardware ECC failure. Thirty comparison videos passed frame-count checks. Protocol changes, failures and recovery are recorded in `EXECUTION_LOG.md`.

## P0: query initialization and depth processing materially change the result

| Pipeline | Mean per-clip 2D delta avg | Mean 3D EPE | Mean of per-clip 3D medians |
|---|---:|---:|---:|
| Original reference-depth pipeline | 0.7795 | 5.5915 | 3.2849 |
| Native-input initialization + nearest working depth | 0.8753 | 4.0502 | 0.0433 |
| Native-input initialization + boundary-aware working depth | 0.8754 | 4.0499 | 0.0433 |
| AllTracker + native nearest lifting | 0.8763 | 6.6848 | 0.0472 |

The practical variants use first-frame INPUT depth, not trajectory depth. Model weights are unchanged. They largely close the earlier average 2D gap on these general synthetic development clips. Boundary-aware resizing has essentially no advantage over simple nearest in this practical setting. Source-group uncertainty does not support claiming superiority over AllTracker, or statistical equivalence.

3D tails remain large. Even GT 2D tracks lifted through native nearest depth have mean 3D EPE 4.4542 dataset units. Good correspondence therefore cannot guarantee correct 3D labels through direct depth lookup.

Separately, identical GT 3D initialization gives reference/bilinear TAPIP3D mean EPE 0.0459 and delta average 0.8588; nearest depth gives 0.0404 and 0.8826. Initialization and subsequent depth both matter. These privileged conditions isolate tracking given a correct 3D query. Input-depth initialization evaluates a different task: extracting the initial 3D point from a 2D query. Do not mix the two protocols in a leaderboard or call the GT-initialized result deployable. Estimated-depth geometry can also disagree with a correct 3D initialization; correct initialization alone does not universally improve projected tracking.

## P1: no universal material-tracking winner

Only C01 and C05 pass the unmodified coordinate/calibration gate. Input geometry is derived from the reference mesh, and PLY metric scale is unverified. These are two short deformable diagnostics, not a broad benchmark.

At stride 1, TAPIP3D has visible material EPE 1.505/1.002 on C01/C05 with full coverage; official TrackDeform3D has 1.610/1.738 with full coverage. AllTracker's conditional EPE is 1.766/0.682, with 91.3%/92.9% coverage. Missing predictions remain failures in relative PCK. At a 2%-of-initial-graph-diagonal threshold, TAPIP3D scores 0.932/0.994 and TrackDeform3D 0.883/0.889.

Coverage matters: even GT-2D lifting retains only about 91% of visible points under strict bilinear sampling at rasterized depth-mask boundaries. Thus missing depth is not solely a correspondence failure. On the same finite subset across all four primary methods, TrackDeform3D is best on C01, while AllTracker is best on C05. Full-set coverage/PCK remain primary; this secondary subset must not replace them. The simple lifting adapter is not claimed to be optimal.

## P2: the first corner hypothesis was not supported

Suppressing corner replacement leaves corner material EPE almost unchanged: C01 7.651→7.656, C05 7.737→7.752. Re-detection alone does not explain the bias.

The post hoc contour experiment identifies a tradeoff. Removing tracking-time contour erosion reduces corner EPE to 2.251/2.327, but increases all-node mean EPE from 1.611/1.738 to 2.412/2.459. Some shape metrics and relative-PCK values improve while mean material EPE worsens. This directly demonstrates why shape agreement cannot substitute for material-point tracking evaluation. Removing erosion is not an overall fix, and the two-factor ablation is not a new-method claim.

## P3: frame-rate degradation is scene-dependent

At the same 19 source timestamps, official TrackDeform3D visible material EPE changes from 1.613 to 1.625 on C01 and 1.763 to 1.827 on C05 when stride increases from 1 to 6. There is no collapse in these two excerpts. Neural baselines are also not uniformly worse at larger strides. The earlier T-shirt sample's shape degradation cannot be generalized to every deformable scene or to material accuracy. Source capture FPS remains unverified.

## Research decision

Prioritize reliable initial query depth and constraints that preserve the initialized material point. The current evidence supports continuing inference-level geometry/identity work before training a world model. The next method must beat nearest/native-depth controls and preserve coverage, while being evaluated on independent calibrated scenes with stronger folding/occlusion. Neither deformability-specific causality nor forecasting improvement is established by this batch.
