# VR-Folding: Six-Model Results

Status: **completed**. 96 evaluation assets (24 per garment category), paired uniform/textured renders. Same 16 queries and source frames for all six systems. Synthetic cloth-only RGB; no hands.

Scored-source coverage: 96/3887 (2.47%) of motion groups found in the cached release inventory; 96/3896 (2.46%) against the paper's reported folding-sequence count. Four separate development assets are excluded from scores. This custom RGB subset is not the official test split; paired appearances do not double source coverage.

## Table 1. Overall tracking and appearance effect

Official TAP-Vid function: AJ = Average Jaccard; delta average = mean PCK at 1/2/4/8/16 normalized pixels; OA = occlusion accuracy. Values are percentages. Complete labels use original trajectory arrays; unknown labels use an explicitly documented validity adapter. These are custom VR-Folding RGB inputs, not the official GarmentTracking 3D protocol.

| System | Temporal access | Uniform AJ | Uniform delta avg | Uniform OA | Textured AJ | Textured delta avg | Textured OA |
|---|---|---:|---:|---:|---:|---:|---:|
| CoTracker3 online | window lookahead | 44.96 | 63.21 | 73.95 | 50.37 | 66.64 | 76.99 |
| AllTracker | window lookahead | 47.66 | 62.11 | 72.35 | 52.46 | 67.92 | 74.92 |
| TAPNext++ | causal | 41.27 | 60.33 | 72.19 | 42.65 | 63.65 | 73.93 |
| Track-On-R | causal | 46.88 | 64.92 | 71.13 | 50.49 | 68.15 | 75.24 |
| BootsTAPIR | offline | 50.99 | 64.78 | 76.78 | 56.64 | 68.95 | 78.90 |
| TAPTRv3 R18 | causal | 43.05 | 63.36 | 77.27 | 43.28 | 67.30 | 74.92 |
| Stationary position control | no tracking | — | 51.96 | — | — | 51.96 | — |

## Table 2. Large motion and reappearance

Cells show **uniform / textured**, percentages. Large motion: >=16 normalized pixels from initialization. Reappearance: first five known-visible exports after >=3 known-hidden, in-frame exports. Position and correct+visible are separate.

| System | Large-motion PCK@4 | Reappearance PCK@4 | Reappearance correct+visible@4 | Texture delta effect [95% CI] |
|---|---:|---:|---:|---:|
| CoTracker3 online | 2.02 / 4.86 | 21.52 / 26.48 | 16.79 / 22.03 | 3.43 [3.01, 3.84] |
| AllTracker | 3.36 / 13.23 | 17.07 / 25.99 | 8.08 / 14.42 | 5.81 [4.98, 6.68] |
| TAPNext++ | 5.10 / 10.93 | 22.09 / 26.46 | 6.37 / 8.97 | 3.32 [2.70, 3.94] |
| Track-On-R | 5.31 / 10.08 | 25.18 / 28.43 | 13.31 / 11.58 | 3.23 [2.68, 3.81] |
| BootsTAPIR | 8.53 / 12.85 | 23.00 / 28.12 | 11.93 / 13.40 | 4.17 [3.67, 4.71] |
| TAPTRv3 R18 | 5.00 / 8.96 | 22.01 / 22.97 | 14.90 / 20.29 | 3.93 [3.32, 4.60] |

Reappearance coverage: 342 events, 1710 scored point-frame samples; 93 eligible assets. N/A means no eligible reference, not zero accuracy.

All statistics weight categories equally, then assets. GT-visible positions are scored even when the prediction is hidden; missing predictions fail. Temporal access and native internal settings differ; do not interpret this table as a controlled memory-mechanism or speed ranking.

[Protocol](PROTOCOL.md) · [Per-asset metrics](per_asset_metrics.csv) · [Machine-readable results](results.json)

[Joint visualization and video](VISUALIZATION.md) · [Completion audit](completion_audit_20261030.json) · [Package provenance](PUBLICATION.md)
