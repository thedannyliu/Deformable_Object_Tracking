# SpatialTrackerV2 execution correction

**The original SpatialTrackerV2 accuracy and throughput are invalid model measurements.** This affects its prior eight DOT runs, eight mask controls, and the first 12 same-host L40S attempts. Other methods and their interventions are unaffected.

During the L40S replay, repeated `No available kernel. Aborting execution.` messages were traced to the released `models/SpaTrackV2/models/tracker3D/co_tracker/utils.py`, `Attention.forward`. It forces Flash-only SDPA for FP32 tensors, then catches the exception and merely prints it. Execution reaches `self.to_out(x)` with the original input instead of an attention result. Producing finite output arrays is therefore insufficient to validate inference.

The earlier “good native 2D but bad native 3D” observation describes this faulty execution path. It cannot support a model-level correspondence/geometry-branch limitation. The original raw outputs remain preserved, and their scores must be labelled invalid rather than used in rankings.

Correction: replace only this attention operation with PyTorch SDPA using FP32-compatible backend selection; propagate failures instead of swallowing them. Use the same checkpoint, precision, geometry, query set, temporal windows and support settings. Validate against the released explicit-attention (`flash=False`) computation at absolute tolerance 1e-5 and relative tolerance 1e-4. Record executed attention calls. Corrected outputs are stored in `results/l40s_spatial_corrected_20260917/`, separate from invalid attempts.

The English deck replaces the SpatialTracker row/plot value with corrected scores, show the failure and correction as an implementation-validity case, and explicitly distinguish original 2D trackers plus depth lifting from native 3D trackers. The earlier Chinese slides remain historical artifacts; their SpatialTracker conclusions are superseded by this correction and the English deck.

The attention parity smoke test runs inside `torch.random.fork_rng`; assertions verify that CPU and CUDA RNG states are unchanged. This preserves the model's random support-point sampling. A preliminary correction that altered RNG was archived separately and is excluded from the final comparison.

## Final controlled replay

Job 5841157 completed in 2m48s on the same physical L40S (GPU-824163df-0421-c83a-e981-b4ca0f42ba4b). All 12 runs execute attention and preserve CPU/CUDA RNG state. At stride 1, repeat 0, C01 material EPE is 4.1844 and PCK@2% is 61.91%; C05 EPE is 2.2881 and PCK is 84.85%. These replace the invalid scores; remaining gaps are specific to this supplied-geometry protocol and two scenes, not a general model ranking. EPE is in native DOT coordinate units.

The adapter now enables corrected attention by default, including its command-line path. `safe_attention=False` is retained only for explicit forensic reproduction of historical invalid execution. No training or checkpoint changes were made.
