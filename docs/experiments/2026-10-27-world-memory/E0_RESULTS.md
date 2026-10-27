# E0 released IWS replay audit

Completed 2026-10-27 using committed package `a5b44b7` from an immutable local
snapshot at `results/world_memory/e0/formal03/code`. IWS upstream is pinned to
`3ba69b41d070d7a56e79c287da5b24a7d90742aa`.

Two 64-step native rollouts per task used seed0, RGB frame0 initialization,
measured robot-FK conditioning and explicit FP32 PyTorch math SDPA. Every requested
frame produced a finite new latent. These are engineering/development results.

| Task | GPU/allocation | Repeats | RGB MSE | Mean PSNR | Pipeline seconds, repeat0 |
|---|---|---|---|---|---|
| PushT cam1 | H200 / 6620542 | 2 | 0.00162718 | 28.4216 dB | 13.110 |
| Rope cam0 | H100 / 6620543 | 2 | 0.00176838 | 27.7823 dB | 16.176 |

RGB scores cover source frames1–64, excluding initialization. Timing includes
encoding, dynamics, decoding and device transfers; excludes model loading,
scoring/video saving. This shared-cluster observation is not a controlled GPU
speed comparison. No physical material-point GT exists for these real episodes.

## Passed checks

- Repeat latent/RGB maximum difference0 for each task; also identical to the
  preceding independent-process attempt02 on the same respective GPU.
- Direct upstream-forward parity maximum difference0.
- Outer10-latent buffer and effective9-history slice maximum difference0.
- Decoder invocation does not change latent trajectory; future RGB and future
  actions do not change earlier predictions.
- Each 64-step run executes64 dynamics forwards,704 attention forwards and195
  decoder forwards (three denoising calls for each of65 images). No attention is
  bypassed. Original Flash-only backend selection is overridden explicitly to
  full math SDPA for FP32 on both GPUs.
- Thirty crop/resize comparisons (three timestamps in ten sources) match the
  upstream `center_crop` implementation exactly.
- Mesh-free URDF FK matches an independent MuJoCo implementation for32 random
  joint configurations at absolute tolerance1e-10. The original upstream action
  conversion body and gripper constants are executed; raw commands remain stored
  separately. Conditioning is explicitly labelled measured-pose conditioning.
- Three new data-contract tests pass in the isolated IWS environment. The
  preceding full tracking suite passed76 tests with1 skip; expanded-suite results
  are tracked separately as new stages are implemented.

The loader excludes344 checkpoint keys belonging to the unused validation FVD
detector; missing model keys are empty and unexpected non-metric keys are rejected.
Excluding a reporting detector does not alter encoder/dynamics/decoder operations.

## Artifacts and failures

Local machine-readable records: `results/world_memory/e0/formal03/{pusht,rope}/audit.json`,
`repeat{0,1}/run.json`, `metrics.json`, `predictions.npz`, `predicted_rgb.npy`,
`comparison.mp4`; input audit `results/world_memory/e0/data_audit.json`.
All records contain checkpoint/config hashes, source hashes, package hashes,
actual operation counts and frame mappings.

Bootstrap failures were retained: home UV-cache quota, a missing transforms3d
dependency and attempt01 OmegaConf dtype assignment failure. Attempt02 passed;
formal03 adds a committed immutable source snapshot. No failed attempt is scored
as a completed replay. GPU/model stochasticity is paired within each task;
claims are limited to the tested inputs and checks.

E1/E2 engineering smoke subsequently completed22/22 branches and verified exact
E1b sham-to-baseline equality. The full registered120+36+84 campaign is a separate
result, pending completion and independent artifact audit.
