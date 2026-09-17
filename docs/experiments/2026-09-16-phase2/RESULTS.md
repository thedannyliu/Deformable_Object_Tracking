# Phase-two inference results

No training. P0 and P1–P3 are development diagnostics; P0b and P2b are explicitly adaptive follow-ups. Original batch results are preserved.

## P0: depth and initialization

Bilinear / nearest / boundary-aware / estimated use identical first-frame GT 3D queries. Original baseline uses its resized input depth for initialization. The *_native_init controls initialize from native first-frame INPUT depth only; they do not use GT trajectory depth. Estimated geometry retains its original first-frame scale calibration.

| Condition | Clips | 2D delta avg | Mean 3D EPE | Mean per-clip 3D median | Finite |
|---|---:|---:|---:|---:|---:|
| alltracker_native_bilinear_lift | 20 | 0.8763 | 6.7868 | 1.7637 | 99.9% |
| alltracker_native_nearest_lift | 20 | 0.8763 | 6.6848 | 0.0472 | 99.9% |
| bilinear | 20 | 0.8588 | 0.0459 | 0.0193 | 100.0% |
| boundary_aware | 20 | 0.8834 | 0.0400 | 0.0159 | 100.0% |
| boundary_aware_native_init | 20 | 0.8754 | 4.0499 | 0.0433 | 100.0% |
| estimated | 20 | 0.6639 | 0.2975 | 0.2207 | 100.0% |
| gt2d_native_bilinear_lift | 20 | 1.0000 | 4.4367 | 0.0484 | 100.0% |
| gt2d_native_nearest_lift | 20 | 1.0000 | 4.4542 | 0.0318 | 100.0% |
| nearest | 20 | 0.8826 | 0.0404 | 0.0160 | 100.0% |
| nearest_native_init | 20 | 0.8753 | 4.0502 | 0.0433 | 100.0% |
| original_bilinear_self_init | 20 | 0.7795 | 5.5915 | 3.2849 | 100.0% |

3D values use dataset units. Depth treatment also changes the existing automatic depth ROI, recorded in each run. The GT initialization conditions diagnose geometry sensitivity; they are not deployable initialization. The native-input conditions are practical within a supplied-depth benchmark, not proof of a deployable monocular system.

| Paired comparison (left minus right) | Source groups | 2D delta difference | Descriptive 95% interval |
|---|---:|---:|---|
| bilinear − original_bilinear_self_init | 8 | 0.0609 | [0.0297, 0.0948] |
| nearest − bilinear | 8 | 0.0148 | [0.0036, 0.0281] |
| boundary_aware − bilinear | 8 | 0.0156 | [0.0042, 0.0289] |
| nearest_native_init − original_bilinear_self_init | 8 | 0.0722 | [0.0384, 0.1097] |
| boundary_aware_native_init − original_bilinear_self_init | 8 | 0.0722 | [0.0381, 0.1099] |
| nearest − estimated | 8 | 0.1348 | [0.0398, 0.2546] |
| boundary_aware_native_init − alltracker_native_nearest_lift | 8 | 0.0071 | [-0.0096, 0.0217] |

Groups merge related camera suffixes and adjacent clips. Intervals are exploratory, not multiplicity-corrected confirmatory tests. Boundary-stratified raw metrics are in `depth_results.json`.

## P1 and P2: material identity at stride 1

Only C01 and C05 passed the strict release-coordinate gate. Depth/masks are derived from reference meshes. GT material binding is fixed at initialization, never rematched later. Raw EPE is in unverified PLY units; normalized EPE divides by the initial graph bounding-box diagonal. Cross-scene raw values are not pooled.

| Scene | Method | Visible material EPE | Finite visible | Relative PCK 2% | Shared-finite EPE | Corner EPE (all) | Reference edge RMSE |
|---|---|---:|---:|---:|---:|---:|---:|
| C01 | static | 29.1668 | 100.0% | 0.436 | 28.6471 | 26.6756 | 0.2636 |
| C01 | official | 1.6095 | 100.0% | 0.883 | 0.9905 | 7.6510 | 1.7836 |
| C01 | no_corner_replacement | 1.6267 | 100.0% | 0.881 | 1.0089 | 7.6560 | 1.7788 |
| C01 | no_contour_erosion | 2.4116 | 100.0% | 0.889 | 2.4124 | 2.2514 | 1.4899 |
| C01 | no_contour_erosion_no_corner_replacement | 2.4755 | 100.0% | 0.850 | 2.4591 | 2.5131 | 1.4849 |
| C01 | tapip3d | 1.5049 | 100.0% | 0.932 | 1.4828 | 1.5290 | 1.2481 |
| C01 | alltracker | 1.7658 | 91.3% | 0.778 | 1.7704 | 0.4378 | 1.6087 |
| C01 | cotracker3_online | 1.5233 | 92.7% | 0.831 | 1.5361 | 0.6831 | 1.4890 |
| C01 | gt2d_lifted | 0.0016 | 91.1% | 0.911 | 0.0014 | 0.0153 | 0.0024 |
| C05 | static | 19.1101 | 100.0% | 0.140 | 18.7680 | 23.9130 | 0.2831 |
| C05 | official | 1.7378 | 100.0% | 0.889 | 1.1956 | 7.7372 | 1.8113 |
| C05 | no_corner_replacement | 1.7836 | 100.0% | 0.889 | 1.2443 | 7.7518 | 1.8143 |
| C05 | no_contour_erosion | 2.4589 | 100.0% | 0.923 | 2.4712 | 2.3267 | 1.4547 |
| C05 | no_contour_erosion_no_corner_replacement | 2.5381 | 100.0% | 0.879 | 2.5318 | 2.6171 | 1.4622 |
| C05 | tapip3d | 1.0021 | 100.0% | 0.994 | 0.9866 | 1.2674 | 0.7505 |
| C05 | alltracker | 0.6818 | 92.9% | 0.929 | 0.6838 | 1.0937 | 0.4281 |
| C05 | cotracker3_online | 0.9258 | 94.0% | 0.940 | 0.8992 | 1.8379 | 0.7724 |
| C05 | gt2d_lifted | 0.0019 | 91.5% | 0.915 | 0.0017 | 0.0134 | 0.0010 |

GT-2D lifting is evaluator-only. Missing predictions remain failures in relative PCK and are accompanied by coverage; EPE is conditional on finite outputs. Even GT-2D lifting loses depth at rasterized mask boundaries under strict bilinear sampling, so coverage loss is not purely RGB-tracker failure. Shared-finite EPE is an added diagnostic restricted to points where all four primary methods produce finite 3D positions; it must not replace the full-set PCK/coverage results. Graph methods additionally use masks/topology. TAPIP3D depth is normalized by the first-frame median, then predictions are converted back for scoring.

The predeclared P2 intervention removes corner replacement only. P2b additionally disables tracking contour erosion in a 2×2 control; all variants preserve the exact official initialization. P2b is post hoc after a negative C01 P2 result. Reference edge RMSE compares predicted edge lengths to actual material-reference edge lengths at each frame, not to an assumed rigid initial graph.

## P3: matched-timestamp material error

Each condition is scored on the same 19 post-initialization source indices (multiples of six). Labels are frame strides, not physical FPS.

| Scene | Stride | Method | Visible material EPE | Finite visible | Relative PCK at 2% |
|---|---:|---|---:|---:|---:|
| C01 | 1 | static | 29.2370 | 100.0% | 0.433 |
| C01 | 1 | official | 1.6133 | 100.0% | 0.883 |
| C01 | 1 | no_corner_replacement | 1.6333 | 100.0% | 0.883 |
| C01 | 1 | tapip3d | 1.5267 | 100.0% | 0.934 |
| C01 | 1 | alltracker | 1.7254 | 91.4% | 0.782 |
| C01 | 1 | cotracker3_online | 1.5112 | 92.5% | 0.833 |
| C01 | 2 | static | 29.2370 | 100.0% | 0.433 |
| C01 | 2 | official | 1.6327 | 100.0% | 0.880 |
| C01 | 2 | no_corner_replacement | 1.6560 | 100.0% | 0.880 |
| C01 | 2 | tapip3d | 1.5757 | 100.0% | 0.912 |
| C01 | 2 | alltracker | 1.7461 | 91.7% | 0.782 |
| C01 | 2 | cotracker3_online | 1.4522 | 93.1% | 0.857 |
| C01 | 3 | static | 29.2370 | 100.0% | 0.433 |
| C01 | 3 | official | 1.6242 | 100.0% | 0.882 |
| C01 | 3 | no_corner_replacement | 1.6379 | 100.0% | 0.882 |
| C01 | 3 | tapip3d | 1.7460 | 100.0% | 0.880 |
| C01 | 3 | alltracker | 1.8620 | 91.5% | 0.770 |
| C01 | 3 | cotracker3_online | 1.5163 | 92.8% | 0.844 |
| C01 | 6 | static | 29.2370 | 100.0% | 0.433 |
| C01 | 6 | official | 1.6255 | 100.0% | 0.879 |
| C01 | 6 | no_corner_replacement | 1.6346 | 100.0% | 0.879 |
| C01 | 6 | tapip3d | 1.5603 | 100.0% | 0.912 |
| C01 | 6 | alltracker | 1.8853 | 91.7% | 0.765 |
| C01 | 6 | cotracker3_online | 1.6536 | 93.4% | 0.816 |
| C05 | 1 | static | 19.4852 | 100.0% | 0.124 |
| C05 | 1 | official | 1.7627 | 100.0% | 0.889 |
| C05 | 1 | no_corner_replacement | 1.8088 | 100.0% | 0.889 |
| C05 | 1 | tapip3d | 1.0223 | 100.0% | 0.994 |
| C05 | 1 | alltracker | 0.6898 | 93.3% | 0.933 |
| C05 | 1 | cotracker3_online | 0.9426 | 94.2% | 0.942 |
| C05 | 2 | static | 19.4852 | 100.0% | 0.124 |
| C05 | 2 | official | 1.7935 | 100.0% | 0.889 |
| C05 | 2 | no_corner_replacement | 1.8110 | 100.0% | 0.889 |
| C05 | 2 | tapip3d | 0.8660 | 100.0% | 1.000 |
| C05 | 2 | alltracker | 0.6708 | 93.3% | 0.933 |
| C05 | 2 | cotracker3_online | 0.9132 | 94.3% | 0.943 |
| C05 | 3 | static | 19.4852 | 100.0% | 0.124 |
| C05 | 3 | official | 1.7910 | 100.0% | 0.889 |
| C05 | 3 | no_corner_replacement | 1.8238 | 100.0% | 0.889 |
| C05 | 3 | tapip3d | 0.8248 | 100.0% | 1.000 |
| C05 | 3 | alltracker | 0.6636 | 93.1% | 0.931 |
| C05 | 3 | cotracker3_online | 0.9068 | 94.6% | 0.946 |
| C05 | 6 | static | 19.4852 | 100.0% | 0.124 |
| C05 | 6 | official | 1.8266 | 100.0% | 0.889 |
| C05 | 6 | no_corner_replacement | 1.8416 | 100.0% | 0.889 |
| C05 | 6 | tapip3d | 0.8327 | 100.0% | 1.000 |
| C05 | 6 | alltracker | 0.6359 | 92.8% | 0.928 |
| C05 | 6 | cotracker3_online | 0.9136 | 94.4% | 0.944 |

## Review and limits

- Two calibrated scenes and short 120-frame excerpts do not constitute a broad deformable benchmark. Other release scenes failed the unmodified coordinate gate.
- No forecasting or training-supervision causal claim is tested. No novelty claim is made for these baseline interventions.
- Raw predictions/GT overlays and figures: `results/3d_audit_phase2/`.
- Protocol and adaptation history: `PROTOCOL.md`, `EXECUTION_LOG.md`.
