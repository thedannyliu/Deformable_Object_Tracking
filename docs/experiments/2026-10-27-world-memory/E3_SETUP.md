# E3 setup, calibration and physical-data failure

Status: **in progress**. Training completion does not establish state retention.

The V1 dataset contains 600 train, 100 validation and 100 test sources per kind,
with static/moving/contact strata. Material geometry IDs and local surface
coordinates remain fixed. Independent integrity checks initially passed all
1600 sources, but that audit checked finite values and rigidity without an
admissible physical envelope. It was insufficient.

The first frozen rigid readout produced validation normalized EPE 1.62. Inspection
of reference coordinates found several rigid contact trajectories with positions
tens to hundreds of meters from the workspace. **V1 rigid data and its six
dynamics models are excluded from primary scientific conclusions.** Their paths,
checkpoints and failed calibration are preserved, without selectively removing
bad seeds. Rope V1 reference coordinates remain within the workspace in the same
screen. A full physical-bound re-audit and solver preflight supersede the initial
integrity audit; they inspect reference physics, not held-out model performance.

A cylindrical-pusher V2 attempt also failed renderer-free preflight: 6/800 seeds
violate bounds or produce solver warnings. No V2 rendering/training was launched.
V3 uses explicit planar XY/yaw rigid joints and a shorter pusher path to avoid
pinning the rigid body against workspace walls. Its full-seed preflight is pending.
This restricts rigid conclusions to planar motion; rope retains articulated 3D
surface coordinates. No full 3D rigid generalization is claimed.

## Shared image codec

Released rope AE transfer to this renderer failed: object-color IoU was zero on
four validation sources per kind. That is a domain calibration failure, not a
memory result. A shared AE was then trained for 500 prescribed FP32 updates on
64 train sources per kind, batch 8, seed 0, original CTM loss, initialized from
released rope encoder/decoder. Dynamics remain separately initialized.

Fixed shared checkpoint SHA256:
`6d695513931ad4356360e708761b9987a3955e6d6b4f63b12b17c9b7954379fb`.
Full source-disjoint validation calibration (100 sources per kind, frames
0/31/50/95; V1 renderer) measured:

| Kind | RGB MSE | Color/segmentation IoU | Centroid error, pixels |
|---|---:|---:|---:|
| Rigid V1 | 0.00012271 | 0.91052 | 0.87662 |
| Rope V1 | 0.00008187 | 0.82610 | 0.47780 |

This only validates observed-image reconstruction and color readout. It does not
validate material correspondence, hidden-state readout or dynamics. Rigid V3
requires renewed codec calibration because the visible pushers change.

## Matched native dynamics training

All 12 V1 models completed 3000 updates: 2 kinds × clean/occlusion × 3 seeds.
The six rigid models are invalid primary candidates for the data reason above;
all training records remain in [E3_TRAINING_V1.csv](E3_TRAINING_V1.csv).
Each run executed 3000 native encoder/dynamics calls and 33000 instrumented
attention calls, and changed an optimized parameter. Final prescribed-step
checkpoints are used; test performance does not select checkpoints.

Shared AE is frozen. Native IWS dynamics use horizon 10, batch 4, learning rate
1e-4, warmup 100. Clean/occlusion conditions share source/window/noise draws and
hardware within seed pairs. Training uses BF16 mixed precision and actual Flash
SDPA forward/backward; evaluation uses FP32 math SDPA with TF32 disabled.
BF16 auto-vs-math numerical checks passed predeclared max/relative thresholds
0.05/0.03 (H200 example 0.01660/0.01051). This is not FP32 equivalence.

Main forecasts receive visible RGB through31, directly encode23–31, then predict
32–95 without future reference RGB/state. Known external-occluder schedule is a
seventh action channel. Duration draws are 4/5/9/10/18/20/36/40, probability0.5;
the full-workspace gray rectangle is [8:120,8:120]. First prediction precedes
any hypothetical current-frame observation injection; there is no such injection
in the native forecast arm.

Native forecast smoke completed four 64-step cases with 64 dynamics/704 attention
calls each. Decoded smoke initially failed a latent-rank assertion; corrected
attempt completed both lengths0/18 with additionally192 decoder calls per case.
These are engineering checks, not evidence of correct trajectories.

## E4 readout development

CPU/GPU native encoder parity passed on A40, max error2.98e-7, threshold2e-5.
Train/validation features were extracted for all sources at lengths0/18 in FP32.
Linear ridge and 2000-step MLP readouts use fixed material IDs; only validation
selects regularization/readout. Action-only and whole-source shuffled-label
controls share targets. Rope V1 validation source-macro normalized EPE is0.02114
for image ridge,0.05037 action-only,0.05675 shuffled-label; MLP0.02449. These are
observed/reference-domain calibration values, not generated-latent memory scores.
Rigid V1 failed calibration as described above and is retained as a negative run.

Local evidence roots: `results/world_memory/e3/`, `results/world_memory/e4/`.
Frozen package snapshots, Slurm IDs, commands and failure details are in the local
world-memory execution runbook. E3–E6 are not yet complete.
