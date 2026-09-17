# Primary sources and claim boundaries

Checked 2026-09-17. Paper claims below are contextual; all presentation result charts come from local frozen experiments, not literature leaderboards.

| Source | Used for | Not evidence for |
|---|---|---|
| [mu0 paper](https://arxiv.org/html/2606.13769v2) | Trace supervision; structural regularization; perception-stack limitations; overall ablation benefits | A demonstrated deformable-specific causal bottleneck |
| [mu0 code](https://github.com/Yoonkyo/mu0) | Local pinned B-spline basis and normalized anchor-relative control-point loss implementation | Exact public TraceExtract reproduction |
| [TraceGen](https://arxiv.org/abs/2511.21690) | Another model learning 3D traces extracted by a data pipeline | Our tested model or a shared exact teacher |
| [PointWorld](https://arxiv.org/html/2601.03782v1) | Action-conditioned 3D flows; Appendix A.6.4 qualitative real-only training behavior and authors' annotation-noise interpretation | A controlled proof that deformable tracking limits all world models |
| [ParticleFormer](https://arxiv.org/abs/2506.23126) | Point-cloud reconstruction supervision without dense correspondence | A locally evaluated challenger |
| [TrackDeform3D](https://arxiv.org/abs/2603.17068), [code](https://github.com/roahmlab/trackDeform3D-core-tracking) | RGB-D deformable tracking with structural/motion constraints; official core reproduced locally | Universal superiority in independent material-point tracking |
| [AllTracker](https://alltracker.github.io/) | Dense high-resolution 2D point correspondence | Independent 3D accuracy from lifting |
| [CoTracker3 code](https://github.com/facebookresearch/co-tracker) | Joint 2D tracking; online long-video mode | CoWTracker results; these are different models |
| [BootsTAP](https://bootstap.github.io/) | Bootstrapped appearance-based point tracking | A completed DOT 3D result in this project |
| [TAPIP3D](https://tapip3d.github.io/) | Persistent 3D geometry tracking; geometry-conditioned design | An intrinsic inability to track deformable material points |

Local sources: `results/common_metrics.json`, first-batch and phase-two reports, and the two new review diagnostics. Exact input hashes are in `slide_provenance.json`; the official basis hash is in `spline_diagnostic.json`.

The six-method expanded source audit and caveats are in [METHOD_COMPARISON.md](METHOD_COMPARISON.md).
