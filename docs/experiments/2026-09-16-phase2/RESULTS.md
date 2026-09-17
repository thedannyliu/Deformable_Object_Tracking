# Phase-two inference results

No training. P0 and P1–P3 are development diagnostics; P0b and P2b are explicitly adaptive follow-ups. Original batch results are preserved.

## P0: depth and initialization

Bilinear / nearest / boundary-aware / estimated use identical first-frame GT 3D queries. Original baseline uses its resized input depth for initialization. The *_native_init controls initialize from native first-frame INPUT depth only; they do not use GT trajectory depth. Estimated geometry retains its original first-frame scale calibration.

| Condition | Clips | 2D delta avg | Mean 3D EPE | Mean per-clip 3D median | Finite |
|---|---:|---:|---:|---:|---:|
| bilinear | 20 | 0.8588 | 0.0459 | 0.0193 | 100.0% |
| boundary_aware | 20 | 0.8834 | 0.0400 | 0.0159 | 100.0% |
| boundary_aware_native_init | 4 | 0.8517 | 2.3495 | 0.0479 | 100.0% |
| estimated | 20 | 0.6639 | 0.2975 | 0.2207 | 100.0% |
| nearest | 20 | 0.8826 | 0.0404 | 0.0160 | 100.0% |
| nearest_native_init | 4 | 0.8524 | 2.3496 | 0.0482 | 100.0% |
| original_bilinear_self_init | 20 | 0.7795 | 5.5915 | 3.2849 | 100.0% |

3D values use dataset units. Depth treatment also changes the existing automatic depth ROI, recorded in each run. The GT initialization conditions diagnose geometry sensitivity; they are not deployable initialization. The native-input conditions are practical within a supplied-depth benchmark, not proof of a deployable monocular system.

| Paired comparison (left minus right) | Source groups | 2D delta difference | Descriptive 95% interval |
|---|---:|---:|---|
| bilinear − original_bilinear_self_init | 8 | 0.0609 | [0.0297, 0.0948] |
| nearest − bilinear | 8 | 0.0148 | [0.0036, 0.0281] |
| boundary_aware − bilinear | 8 | 0.0156 | [0.0042, 0.0289] |
| nearest_native_init − original_bilinear_self_init | 4 | 0.0432 | [0.0304, 0.0524] |
| boundary_aware_native_init − original_bilinear_self_init | 4 | 0.0425 | [0.0291, 0.0523] |
| nearest − estimated | 8 | 0.1348 | [0.0398, 0.2546] |

Groups merge related camera suffixes and adjacent clips. Intervals are exploratory, not multiplicity-corrected confirmatory tests. Boundary-stratified raw metrics are in `depth_results.json`.

## P1 and P2: material identity at stride 1

Only C01 and C05 passed the strict release-coordinate gate. Depth/masks are derived from reference meshes. GT material binding is fixed at initialization, never rematched later. Raw EPE is in unverified PLY units; normalized EPE divides by the initial graph bounding-box diagonal. Cross-scene raw values are not pooled.

| Scene | Method | Visible material EPE | Normalized EPE | Finite visible | Corner EPE (all) | Reference edge RMSE |
|---|---|---:|---:|---:|---:|---:|
| C01 | static | 29.1668 | 0.1483 | 100.0% | 26.6756 | 0.2636 |
| C01 | official | 1.6095 | 0.0082 | 100.0% | 7.6510 | 1.7836 |
| C01 | no_corner_replacement | 1.6267 | 0.0083 | 100.0% | 7.6560 | 1.7788 |
| C01 | no_contour_erosion | 2.4116 | 0.0123 | 100.0% | 2.2514 | 1.4899 |
| C01 | no_contour_erosion_no_corner_replacement | 2.4755 | 0.0126 | 100.0% | 2.5131 | 1.4849 |
| C01 | gt2d_lifted | 0.0016 | 0.0000 | 91.1% | 0.0153 | 0.0024 |
| C05 | static | 19.1101 | 0.0959 | 100.0% | 23.9130 | 0.2831 |
| C05 | official | 1.7378 | 0.0087 | 100.0% | 7.7372 | 1.8113 |
| C05 | no_corner_replacement | 1.7836 | 0.0089 | 100.0% | 7.7518 | 1.8143 |
| C05 | no_contour_erosion | 2.4589 | 0.0123 | 100.0% | 2.3267 | 1.4547 |
| C05 | no_contour_erosion_no_corner_replacement | 2.5381 | 0.0127 | 100.0% | 2.6171 | 1.4622 |
| C05 | gt2d_lifted | 0.0019 | 0.0000 | 91.5% | 0.0134 | 0.0010 |

GT-2D lifting is evaluator-only. Missing predictions remain failures in relative PCK and are accompanied by coverage; EPE is conditional on finite outputs. Graph methods additionally use masks/topology. TAPIP3D depth is normalized by the first-frame median, then predictions are converted back for scoring.

The predeclared P2 intervention removes corner replacement only. P2b additionally disables tracking contour erosion in a 2×2 control; all variants preserve the exact official initialization. P2b is post hoc after a negative C01 P2 result. Reference edge RMSE compares predicted edge lengths to actual material-reference edge lengths at each frame, not to an assumed rigid initial graph.

## P3: matched-timestamp material error

Each condition is scored on the same 19 post-initialization source indices (multiples of six). Labels are frame strides, not physical FPS.

| Scene | Stride | Method | Visible material EPE | Finite visible | Relative PCK at 2% |
|---|---:|---|---:|---:|---:|
| C01 | 1 | static | 29.2370 | 100.0% | 0.433 |
| C01 | 1 | official | 1.6133 | 100.0% | 0.883 |
| C01 | 1 | no_corner_replacement | 1.6333 | 100.0% | 0.883 |
| C01 | 2 | static | 29.2370 | 100.0% | 0.433 |
| C01 | 2 | official | 1.6327 | 100.0% | 0.880 |
| C01 | 2 | no_corner_replacement | 1.6560 | 100.0% | 0.880 |
| C01 | 3 | static | 29.2370 | 100.0% | 0.433 |
| C01 | 3 | official | 1.6242 | 100.0% | 0.882 |
| C01 | 3 | no_corner_replacement | 1.6379 | 100.0% | 0.882 |
| C01 | 6 | static | 29.2370 | 100.0% | 0.433 |
| C01 | 6 | official | 1.6255 | 100.0% | 0.879 |
| C01 | 6 | no_corner_replacement | 1.6346 | 100.0% | 0.879 |
| C05 | 1 | static | 19.4852 | 100.0% | 0.124 |
| C05 | 1 | official | 1.7627 | 100.0% | 0.889 |
| C05 | 1 | no_corner_replacement | 1.8088 | 100.0% | 0.889 |
| C05 | 2 | static | 19.4852 | 100.0% | 0.124 |
| C05 | 2 | official | 1.7935 | 100.0% | 0.889 |
| C05 | 2 | no_corner_replacement | 1.8110 | 100.0% | 0.889 |
| C05 | 3 | static | 19.4852 | 100.0% | 0.124 |
| C05 | 3 | official | 1.7910 | 100.0% | 0.889 |
| C05 | 3 | no_corner_replacement | 1.8238 | 100.0% | 0.889 |
| C05 | 6 | static | 19.4852 | 100.0% | 0.124 |
| C05 | 6 | official | 1.8266 | 100.0% | 0.889 |
| C05 | 6 | no_corner_replacement | 1.8416 | 100.0% | 0.889 |

## Review and limits

- Two calibrated scenes and short 120-frame excerpts do not constitute a broad deformable benchmark. Other release scenes failed the unmodified coordinate gate.
- No forecasting or training-supervision causal claim is tested. No novelty claim is made for these baseline interventions.
- Raw predictions/GT overlays and figures: `results/3d_audit_phase2/`.
- Protocol and adaptation history: `PROTOCOL.md`, `EXECUTION_LOG.md`.
