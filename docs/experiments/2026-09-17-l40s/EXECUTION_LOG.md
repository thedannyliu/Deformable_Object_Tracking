# Execution log

- User requested same-hardware L40S frequency measurements while translating the progress deck to English, and an executive summary on the first slide.
- Recorded PROTOCOL.md before inference. Submitted job 5841037 for 72 sequential runs on one L40S allocation, eight CPU threads and 48 GB host memory. Excluded the node with the documented prior ECC failure.
- Job started on atl1-1-03-004-23-0. GPU: NVIDIA L40S, UUID GPU-824163df-0421-c83a-e981-b4ca0f42ba4b. CPU: Intel Xeon Gold 6548Y+. TrackDeform3D remains CPU-only on this same host.
- Added an optional CoW precision argument so this benchmark preserves FP16 on L40S; existing callers retain their previous automatic dtype behavior. Other inference configurations are unchanged.
- The comparison controls hardware, source frames and queries, while retaining each method's native resolution, context and timing scope. Repeats are independent first-pass core timings, not warmed steady-state latency or end-to-end tracking latency.
- Interim replay checks: native TAPIP3D XYZ and 2D outputs for both stride-1 scenes exactly match previous predictions; AllTracker and CoTracker3 2D also match exactly. CoW C01 has small cross-device differences (mean 0.0073 original pixels, maximum 0.2636), so the new frequency curve will be scored from the replay rather than copied.
- Three independent first-pass timings expose substantial first-run variation: C01 TAPIP3D ranges from 3.66 to 53.72 FPS (median 53.71). Preserve the range and the first-pass scope; do not label the median warmed steady-state or online latency.

- Validity issue discovered during SpatialTracker FP32 replay: the released Flash-only attention catches an unsupported-kernel error and continues with unchanged inputs. This is a skipped operation, not a backend fallback. The prior V100 logs contain the same errors; those Spatial accuracy interpretations are withdrawn. Other trackers are unaffected.
- Preserved the 12 invalid L40S attempts. Scheduled corrected job 5841081 after the original job, pinned to the same host. It replaces only the attention operation with FP32-compatible SDPA, validates against explicit attention, records executed calls and retains all other inputs/settings. The comparison requires 60 valid original runs plus 12 corrected runs.
- User requested explicit 2D / 3D labels on the comparison slide; added these to method names and clarified external depth lifting for the three 2D trackers.

- Original job 5841037 completed all 72 attempts in 23m39s. Its 12 SpatialTracker runs remain invalid and are excluded from the primary comparison. Corrected job 5841081 started on the same host after it; no tracker jobs overlap.
- The corrected-attention smoke test initially altered global PyTorch RNG state. SpatialTracker samples support tracks using that RNG, so this would confound an attention-only intervention. Added `torch.random.fork_rng` around the numerical smoke test to preserve CPU/CUDA RNG exactly. Archive the preliminary correction separately and repeat all 12 corrected settings. Only the RNG-preserving rerun is used in final tables. No weights, precision or support configuration are changed.

## Final completion

- Job 5841037: completed, 23m39s; 60 valid runs plus 12 invalid SpatialTracker attempts.
- Job 5841081: completed, 2m55s; 12 preliminary corrected runs archived because the validation changed RNG state.
- Job 5841157: completed, 2m48s; 12 final corrected runs, attention execution and RNG preservation verified.
- All allocations used the same host and physical L40S UUID. The evaluator validates 72 retained runs and identical common evaluation counts across strides. There were 96 total attempts and no training.
- Corrected SpatialTracker stride-1 PCK@2%: C01 61.91%, C05 84.85%. The earlier 61.26% preliminary C01 figure is superseded by the RNG-preserved replay.
- Corrected attention is now the adapter default, preventing silent invalid future CLI runs.

## Artifact validation

English deck export completed: 36 slides, two embedded H.264 videos, all English slide text and notes, valid page numbering and no missing font glyphs. Visually inspected executive summary, native-3D chart, execution correction, frequency curves, throughput table and the 2D/3D-labelled tracker matrix. Python syntax checks and `git diff --check` passed. PDF/HTML are layout previews rather than native Office exports. Artifact and benchmark SHA-256 values are recorded in `../2026-09-17-review/english/validation.json`.
