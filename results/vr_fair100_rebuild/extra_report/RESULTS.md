# VR-Folding: DiTallTracker against the team runs and the published systems

Percentages on the 96-asset held-out cohort (192 clips, uniform and textured). Each condition is an equal-category mean over assets; a mean column averages the two conditions, as in the team table. Large motion: points at least 16 px (at 256x256) from their start. Reappearance: the first five visible frames after at least three hidden ones. Brackets: 95% asset-bootstrap interval of the paired mean-AJ difference (this checkpoint's 512 px row minus the row; 256 px if only that one ran).

## alltracker_released

96 held-out assets (Tshirt 24, Trousers 24, Top 24, Skirt 24) — the full cohort.

| Model / training variant | Start → end step or setting | Mean AJ | Large motion PCK@4 | Reappearance PCK@4 | Reappearance correct + visible@4 | Mean AJ difference [95% CI] |
|---|---|---:|---:|---:|---:|---:|
| **AllTracker released (alltracker.pth), this adapter, 256 px** | 256 px (native), 4 iters | 46.97 | 6.95 | 18.97 | 11.87 | — |
| CogVideoX + CoTracker3, fresh | 0 → 496 | 40.77 | 0.84 | 14.63 | 4.49 | 6.20 [+4.86, +7.54] |
| CogVideoX + CoTracker3, released | 0 → 496 | 54.01 | 17.15 | 32.10 | 6.45 | -7.04 [-8.02, -6.02] |
| CogVideoX + AllTracker, 4 px target | 0 → 496 | 31.49 | 2.93 | 13.00 | 9.90 | 15.48 [+14.31, +16.70] |
| CogVideoX + AllTracker, five radii | 0 → 496 | 30.97 | 2.65 | 9.85 | 7.74 | 16.00 [+14.81, +17.24] |
| Native AllTracker, VR continuation | 496 → 992 | 8.98 | 0.92 | 11.57 | 0.00 | 38.00 [+36.59, +39.42] |
| WAN + AllTracker, joint matching | 496 → 992 | 31.99 | 2.62 | 13.01 | 8.23 | 14.98 [+13.89, +16.11] |
| WAN + AllTracker, separate matching | 496 → 992 | 26.14 | 0.25 | 12.06 | 4.65 | 20.83 [+19.62, +22.16] |
| WAN + AllTracker, standard loss | 25,600 → 26,096 | 37.79 | 12.04 | 27.53 | 23.83 | 9.18 [+7.80, +10.57] |
| WAN + AllTracker, 2x hidden loss | 25,600 → 26,096 | 38.17 | 11.88 | 25.52 | 19.82 | 8.81 [+7.43, +10.23] |
| WAN + AllTracker, 4 px target | 26,096 → 26,592 | 37.80 | 13.55 | 27.80 | 23.61 | 9.18 [+7.81, +10.50] |
| WAN + AllTracker, five radii | 26,096 → 26,592 | 38.26 | 13.57 | 28.12 | 22.24 | 8.72 [+7.36, +10.03] |
| BootsTAPIR | released checkpoint | 53.82 | 10.69 | 25.56 | 12.66 | -6.85 [-7.67, -6.05] |
| AllTracker | released checkpoint | 50.06 | 8.30 | 21.53 | 11.25 | -3.09 [-3.74, -2.40] |
| Track-On-R | released checkpoint | 48.68 | 7.69 | 26.81 | 12.44 | -1.71 [-2.82, -0.59] |
| CoTracker3 online | released checkpoint | 47.66 | 3.44 | 24.00 | 19.41 | -0.69 [-1.79, +0.34] |
| TAPTRv3 R18 | released checkpoint | 43.17 | 6.98 | 22.49 | 17.60 | 3.81 [+2.77, +4.85] |
| TAPNext++ | released checkpoint | 41.96 | 8.02 | 24.27 | 7.67 | 5.01 [+3.90, +6.12] |

| Model / training variant | Uniform AJ | Uniform delta avg | Uniform OA | Textured AJ | Textured delta avg | Textured OA |
|---|---:|---:|---:|---:|---:|---:|
| **AllTracker released (alltracker.pth), this adapter, 256 px** | 44.70 | 60.96 | 71.66 | 49.25 | 65.61 | 73.98 |
| CogVideoX + CoTracker3, fresh | 40.16 | 53.32 | 71.51 | 41.39 | 53.63 | 72.47 |
| CogVideoX + CoTracker3, released | 52.39 | 68.65 | 75.73 | 55.64 | 72.21 | 76.98 |
| CogVideoX + AllTracker, 4 px target | 31.45 | 54.67 | 62.53 | 31.53 | 54.88 | 62.00 |
| CogVideoX + AllTracker, five radii | 30.94 | 54.24 | 63.03 | 31.00 | 54.13 | 63.10 |
| Native AllTracker, VR continuation | 9.07 | 53.17 | 49.29 | 8.88 | 53.14 | 49.19 |
| WAN + AllTracker, joint matching | 32.28 | 54.83 | 62.28 | 31.71 | 54.78 | 61.83 |
| WAN + AllTracker, separate matching | 26.46 | 52.29 | 60.78 | 25.81 | 52.18 | 60.55 |
| WAN + AllTracker, standard loss | 37.56 | 63.50 | 73.42 | 38.02 | 64.23 | 73.25 |
| WAN + AllTracker, 2x hidden loss | 37.86 | 63.05 | 74.08 | 38.47 | 63.81 | 74.28 |
| WAN + AllTracker, 4 px target | 37.37 | 63.86 | 71.64 | 38.23 | 65.05 | 71.73 |
| WAN + AllTracker, five radii | 37.79 | 64.08 | 71.58 | 38.73 | 65.16 | 71.82 |
| BootsTAPIR | 50.99 | 64.78 | 76.78 | 56.64 | 68.95 | 78.90 |
| AllTracker | 47.66 | 62.11 | 72.35 | 52.46 | 67.92 | 74.92 |
| Track-On-R | 46.88 | 64.92 | 71.13 | 50.49 | 68.15 | 75.24 |
| CoTracker3 online | 44.96 | 63.21 | 73.95 | 50.37 | 66.64 | 76.99 |
| TAPTRv3 R18 | 43.05 | 63.36 | 77.27 | 43.28 | 67.30 | 74.92 |
| TAPNext++ | 41.27 | 60.33 | 72.19 | 42.65 | 63.65 | 73.93 |

## lora_8h

96 held-out assets (Tshirt 24, Trousers 24, Top 24, Skirt 24) — the full cohort.

| Model / training variant | Start → end step or setting | Mean AJ | Large motion PCK@4 | Reappearance PCK@4 | Reappearance correct + visible@4 | Mean AJ difference [95% CI] |
|---|---|---:|---:|---:|---:|---:|
| **DiTallTracker lora_8h (step 5925), 256 px** | 256 px (native), 4 iters | 49.76 | 7.14 | 19.15 | 11.68 | — |
| CogVideoX + CoTracker3, fresh | 0 → 496 | 40.77 | 0.84 | 14.63 | 4.49 | 8.99 [+7.73, +10.26] |
| CogVideoX + CoTracker3, released | 0 → 496 | 54.01 | 17.15 | 32.10 | 6.45 | -4.25 [-5.15, -3.39] |
| CogVideoX + AllTracker, 4 px target | 0 → 496 | 31.49 | 2.93 | 13.00 | 9.90 | 18.27 [+17.05, +19.48] |
| CogVideoX + AllTracker, five radii | 0 → 496 | 30.97 | 2.65 | 9.85 | 7.74 | 18.79 [+17.64, +19.98] |
| Native AllTracker, VR continuation | 496 → 992 | 8.98 | 0.92 | 11.57 | 0.00 | 40.79 [+39.42, +42.21] |
| WAN + AllTracker, joint matching | 496 → 992 | 31.99 | 2.62 | 13.01 | 8.23 | 17.77 [+16.69, +18.85] |
| WAN + AllTracker, separate matching | 496 → 992 | 26.14 | 0.25 | 12.06 | 4.65 | 23.62 [+22.44, +24.87] |
| WAN + AllTracker, standard loss | 25,600 → 26,096 | 37.79 | 12.04 | 27.53 | 23.83 | 11.97 [+10.58, +13.36] |
| WAN + AllTracker, 2x hidden loss | 25,600 → 26,096 | 38.17 | 11.88 | 25.52 | 19.82 | 11.60 [+10.22, +12.97] |
| WAN + AllTracker, 4 px target | 26,096 → 26,592 | 37.80 | 13.55 | 27.80 | 23.61 | 11.97 [+10.61, +13.29] |
| WAN + AllTracker, five radii | 26,096 → 26,592 | 38.26 | 13.57 | 28.12 | 22.24 | 11.51 [+10.18, +12.78] |
| BootsTAPIR | released checkpoint | 53.82 | 10.69 | 25.56 | 12.66 | -4.06 [-4.79, -3.32] |
| AllTracker | released checkpoint | 50.06 | 8.30 | 21.53 | 11.25 | -0.30 [-0.88, +0.31] |
| Track-On-R | released checkpoint | 48.68 | 7.69 | 26.81 | 12.44 | 1.08 [-0.03, +2.23] |
| CoTracker3 online | released checkpoint | 47.66 | 3.44 | 24.00 | 19.41 | 2.10 [+1.07, +3.10] |
| TAPTRv3 R18 | released checkpoint | 43.17 | 6.98 | 22.49 | 17.60 | 6.59 [+5.58, +7.73] |
| TAPNext++ | released checkpoint | 41.96 | 8.02 | 24.27 | 7.67 | 7.80 [+6.78, +8.82] |

| Model / training variant | Uniform AJ | Uniform delta avg | Uniform OA | Textured AJ | Textured delta avg | Textured OA |
|---|---:|---:|---:|---:|---:|---:|
| **DiTallTracker lora_8h (step 5925), 256 px** | 47.80 | 62.03 | 73.56 | 51.72 | 66.52 | 75.76 |
| CogVideoX + CoTracker3, fresh | 40.16 | 53.32 | 71.51 | 41.39 | 53.63 | 72.47 |
| CogVideoX + CoTracker3, released | 52.39 | 68.65 | 75.73 | 55.64 | 72.21 | 76.98 |
| CogVideoX + AllTracker, 4 px target | 31.45 | 54.67 | 62.53 | 31.53 | 54.88 | 62.00 |
| CogVideoX + AllTracker, five radii | 30.94 | 54.24 | 63.03 | 31.00 | 54.13 | 63.10 |
| Native AllTracker, VR continuation | 9.07 | 53.17 | 49.29 | 8.88 | 53.14 | 49.19 |
| WAN + AllTracker, joint matching | 32.28 | 54.83 | 62.28 | 31.71 | 54.78 | 61.83 |
| WAN + AllTracker, separate matching | 26.46 | 52.29 | 60.78 | 25.81 | 52.18 | 60.55 |
| WAN + AllTracker, standard loss | 37.56 | 63.50 | 73.42 | 38.02 | 64.23 | 73.25 |
| WAN + AllTracker, 2x hidden loss | 37.86 | 63.05 | 74.08 | 38.47 | 63.81 | 74.28 |
| WAN + AllTracker, 4 px target | 37.37 | 63.86 | 71.64 | 38.23 | 65.05 | 71.73 |
| WAN + AllTracker, five radii | 37.79 | 64.08 | 71.58 | 38.73 | 65.16 | 71.82 |
| BootsTAPIR | 50.99 | 64.78 | 76.78 | 56.64 | 68.95 | 78.90 |
| AllTracker | 47.66 | 62.11 | 72.35 | 52.46 | 67.92 | 74.92 |
| Track-On-R | 46.88 | 64.92 | 71.13 | 50.49 | 68.15 | 75.24 |
| CoTracker3 online | 44.96 | 63.21 | 73.95 | 50.37 | 66.64 | 76.99 |
| TAPTRv3 R18 | 43.05 | 63.36 | 77.27 | 43.28 | 67.30 | 74.92 |
| TAPNext++ | 41.27 | 60.33 | 72.19 | 42.65 | 63.65 | 73.93 |

## quick_control

96 held-out assets (Tshirt 24, Trousers 24, Top 24, Skirt 24) — the full cohort.

| Model / training variant | Start → end step or setting | Mean AJ | Large motion PCK@4 | Reappearance PCK@4 | Reappearance correct + visible@4 | Mean AJ difference [95% CI] |
|---|---|---:|---:|---:|---:|---:|
| **AllTracker control quick_control (step 2000), 256 px** | 256 px (native), 4 iters | 48.95 | 6.85 | 20.03 | 12.47 | — |
| CogVideoX + CoTracker3, fresh | 0 → 496 | 40.77 | 0.84 | 14.63 | 4.49 | 8.18 [+6.87, +9.48] |
| CogVideoX + CoTracker3, released | 0 → 496 | 54.01 | 17.15 | 32.10 | 6.45 | -5.06 [-6.00, -4.16] |
| CogVideoX + AllTracker, 4 px target | 0 → 496 | 31.49 | 2.93 | 13.00 | 9.90 | 17.46 [+16.19, +18.67] |
| CogVideoX + AllTracker, five radii | 0 → 496 | 30.97 | 2.65 | 9.85 | 7.74 | 17.98 [+16.79, +19.21] |
| Native AllTracker, VR continuation | 496 → 992 | 8.98 | 0.92 | 11.57 | 0.00 | 39.97 [+38.52, +41.43] |
| WAN + AllTracker, joint matching | 496 → 992 | 31.99 | 2.62 | 13.01 | 8.23 | 16.96 [+15.83, +18.05] |
| WAN + AllTracker, separate matching | 496 → 992 | 26.14 | 0.25 | 12.06 | 4.65 | 22.81 [+21.63, +24.14] |
| WAN + AllTracker, standard loss | 25,600 → 26,096 | 37.79 | 12.04 | 27.53 | 23.83 | 11.16 [+9.72, +12.56] |
| WAN + AllTracker, 2x hidden loss | 25,600 → 26,096 | 38.17 | 11.88 | 25.52 | 19.82 | 10.78 [+9.38, +12.20] |
| WAN + AllTracker, 4 px target | 26,096 → 26,592 | 37.80 | 13.55 | 27.80 | 23.61 | 11.16 [+9.75, +12.53] |
| WAN + AllTracker, five radii | 26,096 → 26,592 | 38.26 | 13.57 | 28.12 | 22.24 | 10.69 [+9.30, +12.00] |
| BootsTAPIR | released checkpoint | 53.82 | 10.69 | 25.56 | 12.66 | -4.87 [-5.64, -4.12] |
| AllTracker | released checkpoint | 50.06 | 8.30 | 21.53 | 11.25 | -1.11 [-1.70, -0.46] |
| Track-On-R | released checkpoint | 48.68 | 7.69 | 26.81 | 12.44 | 0.27 [-0.79, +1.38] |
| CoTracker3 online | released checkpoint | 47.66 | 3.44 | 24.00 | 19.41 | 1.29 [+0.24, +2.30] |
| TAPTRv3 R18 | released checkpoint | 43.17 | 6.98 | 22.49 | 17.60 | 5.78 [+4.81, +6.81] |
| TAPNext++ | released checkpoint | 41.96 | 8.02 | 24.27 | 7.67 | 6.99 [+5.91, +8.06] |

| Model / training variant | Uniform AJ | Uniform delta avg | Uniform OA | Textured AJ | Textured delta avg | Textured OA |
|---|---:|---:|---:|---:|---:|---:|
| **AllTracker control quick_control (step 2000), 256 px** | 47.03 | 62.03 | 72.86 | 50.87 | 66.51 | 75.09 |
| CogVideoX + CoTracker3, fresh | 40.16 | 53.32 | 71.51 | 41.39 | 53.63 | 72.47 |
| CogVideoX + CoTracker3, released | 52.39 | 68.65 | 75.73 | 55.64 | 72.21 | 76.98 |
| CogVideoX + AllTracker, 4 px target | 31.45 | 54.67 | 62.53 | 31.53 | 54.88 | 62.00 |
| CogVideoX + AllTracker, five radii | 30.94 | 54.24 | 63.03 | 31.00 | 54.13 | 63.10 |
| Native AllTracker, VR continuation | 9.07 | 53.17 | 49.29 | 8.88 | 53.14 | 49.19 |
| WAN + AllTracker, joint matching | 32.28 | 54.83 | 62.28 | 31.71 | 54.78 | 61.83 |
| WAN + AllTracker, separate matching | 26.46 | 52.29 | 60.78 | 25.81 | 52.18 | 60.55 |
| WAN + AllTracker, standard loss | 37.56 | 63.50 | 73.42 | 38.02 | 64.23 | 73.25 |
| WAN + AllTracker, 2x hidden loss | 37.86 | 63.05 | 74.08 | 38.47 | 63.81 | 74.28 |
| WAN + AllTracker, 4 px target | 37.37 | 63.86 | 71.64 | 38.23 | 65.05 | 71.73 |
| WAN + AllTracker, five radii | 37.79 | 64.08 | 71.58 | 38.73 | 65.16 | 71.82 |
| BootsTAPIR | 50.99 | 64.78 | 76.78 | 56.64 | 68.95 | 78.90 |
| AllTracker | 47.66 | 62.11 | 72.35 | 52.46 | 67.92 | 74.92 |
| Track-On-R | 46.88 | 64.92 | 71.13 | 50.49 | 68.15 | 75.24 |
| CoTracker3 online | 44.96 | 63.21 | 73.95 | 50.37 | 66.64 | 76.99 |
| TAPTRv3 R18 | 43.05 | 63.36 | 77.27 | 43.28 | 67.30 | 74.92 |
| TAPNext++ | 41.27 | 60.33 | 72.19 | 42.65 | 63.65 | 73.93 |

## quick_dit

96 held-out assets (Tshirt 24, Trousers 24, Top 24, Skirt 24) — the full cohort.

| Model / training variant | Start → end step or setting | Mean AJ | Large motion PCK@4 | Reappearance PCK@4 | Reappearance correct + visible@4 | Mean AJ difference [95% CI] |
|---|---|---:|---:|---:|---:|---:|
| **DiTallTracker quick_dit (step 2000), 256 px** | 256 px (native), 4 iters | 48.81 | 7.39 | 20.11 | 13.05 | — |
| CogVideoX + CoTracker3, fresh | 0 → 496 | 40.77 | 0.84 | 14.63 | 4.49 | 8.04 [+6.73, +9.34] |
| CogVideoX + CoTracker3, released | 0 → 496 | 54.01 | 17.15 | 32.10 | 6.45 | -5.20 [-6.16, -4.28] |
| CogVideoX + AllTracker, 4 px target | 0 → 496 | 31.49 | 2.93 | 13.00 | 9.90 | 17.32 [+16.06, +18.55] |
| CogVideoX + AllTracker, five radii | 0 → 496 | 30.97 | 2.65 | 9.85 | 7.74 | 17.84 [+16.60, +19.08] |
| Native AllTracker, VR continuation | 496 → 992 | 8.98 | 0.92 | 11.57 | 0.00 | 39.84 [+38.42, +41.28] |
| WAN + AllTracker, joint matching | 496 → 992 | 31.99 | 2.62 | 13.01 | 8.23 | 16.82 [+15.70, +17.95] |
| WAN + AllTracker, separate matching | 496 → 992 | 26.14 | 0.25 | 12.06 | 4.65 | 22.68 [+21.51, +23.95] |
| WAN + AllTracker, standard loss | 25,600 → 26,096 | 37.79 | 12.04 | 27.53 | 23.83 | 11.02 [+9.59, +12.44] |
| WAN + AllTracker, 2x hidden loss | 25,600 → 26,096 | 38.17 | 11.88 | 25.52 | 19.82 | 10.65 [+9.25, +12.05] |
| WAN + AllTracker, 4 px target | 26,096 → 26,592 | 37.80 | 13.55 | 27.80 | 23.61 | 11.02 [+9.63, +12.39] |
| WAN + AllTracker, five radii | 26,096 → 26,592 | 38.26 | 13.57 | 28.12 | 22.24 | 10.56 [+9.19, +11.89] |
| BootsTAPIR | released checkpoint | 53.82 | 10.69 | 25.56 | 12.66 | -5.01 [-5.78, -4.25] |
| AllTracker | released checkpoint | 50.06 | 8.30 | 21.53 | 11.25 | -1.25 [-1.86, -0.61] |
| Track-On-R | released checkpoint | 48.68 | 7.69 | 26.81 | 12.44 | 0.13 [-0.99, +1.27] |
| CoTracker3 online | released checkpoint | 47.66 | 3.44 | 24.00 | 19.41 | 1.15 [+0.04, +2.19] |
| TAPTRv3 R18 | released checkpoint | 43.17 | 6.98 | 22.49 | 17.60 | 5.65 [+4.62, +6.72] |
| TAPNext++ | released checkpoint | 41.96 | 8.02 | 24.27 | 7.67 | 6.85 [+5.78, +7.92] |

| Model / training variant | Uniform AJ | Uniform delta avg | Uniform OA | Textured AJ | Textured delta avg | Textured OA |
|---|---:|---:|---:|---:|---:|---:|
| **DiTallTracker quick_dit (step 2000), 256 px** | 46.74 | 62.35 | 72.79 | 50.88 | 66.71 | 75.12 |
| CogVideoX + CoTracker3, fresh | 40.16 | 53.32 | 71.51 | 41.39 | 53.63 | 72.47 |
| CogVideoX + CoTracker3, released | 52.39 | 68.65 | 75.73 | 55.64 | 72.21 | 76.98 |
| CogVideoX + AllTracker, 4 px target | 31.45 | 54.67 | 62.53 | 31.53 | 54.88 | 62.00 |
| CogVideoX + AllTracker, five radii | 30.94 | 54.24 | 63.03 | 31.00 | 54.13 | 63.10 |
| Native AllTracker, VR continuation | 9.07 | 53.17 | 49.29 | 8.88 | 53.14 | 49.19 |
| WAN + AllTracker, joint matching | 32.28 | 54.83 | 62.28 | 31.71 | 54.78 | 61.83 |
| WAN + AllTracker, separate matching | 26.46 | 52.29 | 60.78 | 25.81 | 52.18 | 60.55 |
| WAN + AllTracker, standard loss | 37.56 | 63.50 | 73.42 | 38.02 | 64.23 | 73.25 |
| WAN + AllTracker, 2x hidden loss | 37.86 | 63.05 | 74.08 | 38.47 | 63.81 | 74.28 |
| WAN + AllTracker, 4 px target | 37.37 | 63.86 | 71.64 | 38.23 | 65.05 | 71.73 |
| WAN + AllTracker, five radii | 37.79 | 64.08 | 71.58 | 38.73 | 65.16 | 71.82 |
| BootsTAPIR | 50.99 | 64.78 | 76.78 | 56.64 | 68.95 | 78.90 |
| AllTracker | 47.66 | 62.11 | 72.35 | 52.46 | 67.92 | 74.92 |
| Track-On-R | 46.88 | 64.92 | 71.13 | 50.49 | 68.15 | 75.24 |
| CoTracker3 online | 44.96 | 63.21 | 73.95 | 50.37 | 66.64 | 76.99 |
| TAPTRv3 R18 | 43.05 | 63.36 | 77.27 | 43.28 | 67.30 | 74.92 |
| TAPNext++ | 41.27 | 60.33 | 72.19 | 42.65 | 63.65 | 73.93 |
