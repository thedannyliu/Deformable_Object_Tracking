# Same-host L40S results

72 valid inference runs on the same L40S host; 12 invalid SpatialTracker attempts excluded. The corrected SpatialTracker replay uses a second allocation with an audited attention fix. CPU TrackDeform3D uses the same host, not the L40S. No training.

| Method | Scene | Median FPS | Range (3 runs) | Precision |
|---|---|---:|---:|---|
| official | C01 | 2.79 | 2.68–2.81 | CPU float64 geometry |
| official | C05 | 2.77 | 2.66–2.79 | CPU float64 geometry |
| tapip3d | C01 | 53.71 | 3.66–53.72 | bf16 autocast |
| tapip3d | C05 | 51.94 | 51.26–52.08 | bf16 autocast |
| alltracker | C01 | 46.12 | 14.85–46.25 | FP32 |
| alltracker | C05 | 46.24 | 46.16–46.26 | FP32 |
| cotracker3_online | C01 | 78.49 | 45.86–78.64 | FP32 |
| cotracker3_online | C05 | 78.31 | 76.85–78.56 | FP32 |
| cowtracker | C01 | 5.78 | 5.78–5.79 | torch.float16 |
| cowtracker | C05 | 5.78 | 5.76–5.79 | torch.float16 |
| spatracker_v2 | C01 | 16.01 | 15.97–16.03 | FP32 |
| spatracker_v2 | C05 | 15.94 | 15.93–15.96 | FP32 |

FPS = input frames / synchronized core seconds. Fresh process/model load per repeat; loading is excluded from core timing, but first-call effects remain. Internal resolution, precision, context and timing scopes differ. This controls hardware, not total work or online latency. External depth/mask generation and 2D lifting are excluded. All four strides are scored on the same 19 source timestamps; capture FPS is unverified.

Full per-run accuracy, timing scopes and provenance are in `results.json`.

SpatialTracker correction: the original FP32 Flash-only path silently skipped attention after an unsupported-kernel exception. Its original accuracy and speed are invalid. The corrected replay executes equivalent FP32 SDPA, checked against explicit attention; weights, queries and geometry are unchanged. Original failed outputs remain available. GPU identifiers for both allocations are recorded in results.json.

The 12 preliminary corrected runs changed RNG state during validation and are also excluded. All final corrected runs preserve CPU/CUDA RNG state. Total attempts in this replay campaign: 96; retained: 72.

## Material accuracy at stride 1

Repeat 0, shared visible material reference, excluding the query frame. EPE uses native DOT coordinate units, not assumed meters. PCK counts missing predictions as failures and uses 2% of the initial reference bounding-box diagonal.

| Method | Scene | Material EPE | PCK@2% |
|---|---|---:|---:|
| alltracker | C01 | 1.7658 | 77.81% |
| cotracker3_online | C01 | 1.5233 | 83.12% |
| cowtracker | C01 | 1.0613 | 90.40% |
| official | C01 | 1.6095 | 88.32% |
| tapip3d | C01 | 1.5049 | 93.20% |
| spatracker_v2 | C01 | 4.1844 | 61.91% |
| alltracker | C05 | 0.6818 | 92.90% |
| cotracker3_online | C05 | 0.9258 | 94.02% |
| cowtracker | C05 | 0.3846 | 90.71% |
| official | C05 | 1.7378 | 88.89% |
| tapip3d | C05 | 1.0021 | 99.44% |
| spatracker_v2 | C05 | 2.2881 | 84.85% |
