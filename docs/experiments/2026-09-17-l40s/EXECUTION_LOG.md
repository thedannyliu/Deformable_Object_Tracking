# Execution log

- User requested same-hardware L40S frequency measurements while translating the progress deck to English, and an executive summary on the first slide.
- Recorded PROTOCOL.md before inference. Submitted job 5841037 for 72 sequential runs on one L40S allocation, eight CPU threads and 48 GB host memory. Excluded the node with the documented prior ECC failure.
- Job started on atl1-1-03-004-23-0. GPU: NVIDIA L40S, UUID GPU-824163df-0421-c83a-e981-b4ca0f42ba4b. CPU: Intel Xeon Gold 6548Y+. TrackDeform3D remains CPU-only on this same host.
- Added an optional CoW precision argument so this benchmark preserves FP16 on L40S; existing callers retain their previous automatic dtype behavior. Other inference configurations are unchanged.
- The comparison controls hardware, source frames and queries, while retaining each method's native resolution, context and timing scope. Repeats are independent first-pass core timings, not warmed steady-state latency or end-to-end tracking latency.
- Interim replay checks: native TAPIP3D XYZ and 2D outputs for both stride-1 scenes exactly match previous predictions; AllTracker and CoTracker3 2D also match exactly. CoW C01 has small cross-device differences (mean 0.0073 original pixels, maximum 0.2636), so the new frequency curve will be scored from the replay rather than copied.
- Three independent first-pass timings expose substantial first-run variation: C01 TAPIP3D ranges from 3.66 to 53.72 FPS (median 53.71). Preserve the range and the first-pass scope; do not label the median warmed steady-state or online latency.
