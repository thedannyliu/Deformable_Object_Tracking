# Codebase and extension guide

## Structure

| Path | Responsibility |
|---|---|
| `tracking_benchmark/cli.py` | Supported team CLI: data → benchmark → eval |
| `scripts/setup_tracking.sh` | Python/CUDA environment setup |
| `configs/benchmark.example.json` | Editable source/split/model plan |
| `configs/trackers.json` | Upstream URLs and pinned source commits |
| `tracking_benchmark/data/` | Dataset adapters, visibility and reference controls |
| `tracking_benchmark/adapters/` | Model adapters |
| `tracking_benchmark/evaluation/metrics.py`, `evaluate_public_gt.py` | Independent GT scoring |
| `tracking_benchmark/campaigns/` | Advanced exact-ray VR campaign and official metric bridge |
| `tests/` | Small set of metric, coordinate and workflow checks |
| `data/`, `checkpoints/`, `external/`, `results/` | Local artifacts; excluded from Git |

`scripts/` publishes three commands only: setup, the CLI launcher and export.
Implementation is grouped under `tracking_benchmark/data/`, `adapters/`,
`evaluation/`, `campaigns/` and `core/`. Use `scripts/tracking.py run` for the
complete workflow; advanced modules can be invoked as `python -m
tracking_benchmark.campaigns.vr_fair_report --help` from the repository root.
Original local scripts and recorded experiment commands remain historical evidence;
the new package owns maintained execution. IWS is excluded.

## Data contract

A prepared clip directory contains:

```text
rgb.npy          uint8 [T,H,W,3], RGB channel order
metadata.json    clip_id, protocol_id, source_sha256, dataset, source_group,
                 working_wh=[W,H], source_frame_ids=[original frame IDs]
queries.json     ordered list of {point_id, frame_id, x, y, clip_id,
                                 protocol_id, source_sha256}
quality.json     adapter/source hashes and dataset-specific checks
# Required only for evaluation:
gt.npz           tracks [T,N,2], visible [T,N], position_labeled [T,N],
                 visibility_labeled [T,N], point_ids [N]
```

Coordinates are floating point `(x,y)` in working-image pixels, with integer
pixel centers. `frame_id` is the index into `rgb.npy`, while `source_frame_ids`
preserves the original source mapping. Never renumber source IDs after clipping.
The supported inference adapters require all queries at the same frame. Do not
reorder material IDs to improve agreement. `gt.npz` is independent reference;
only original queries are passed into inference. Oracle/requery controls must be
explicitly identified and scored separately.

A prediction directory contains `predictions.npz` with `tracks [T,N,2]`,
`visible [T,N]`, `visibility_score [T,N]`, `queries [N,3]` in `(t,x,y)` order,
and `point_ids [N]`, plus `run.json`. Predictions retain the complete input timeline;
prequery coordinates are NaN and prequery visibility is false.

## Key functions

| Function | Location | What to change it for |
|---|---|---|
| `validate_clip` | `tracking_benchmark/cli.py` | Prepared input/query/GT validation |
| `run_pipeline`, `benchmark`, `evaluate_campaign` | `tracking_benchmark/cli.py` | Team preflight, complete run pipeline and orchestration |
| `prepare_dot`, `prepare_robotap`, `prepare_vr` | `tracking_benchmark/data/public_gt_data.py` | Released dataset conversion |
| `save_clip` | `tracking_benchmark/data/public_gt_data.py` | Common data layout, source frames, hashes |
| `select_spread` | `tracking_benchmark/data/public_gt_data.py` | Frame-zero spatial query selection |
| `raster`, `geometry_visibility` | `tracking_benchmark/data/public_gt_data.py` | Basic rendering/proxy visibility |
| `exact_visibility`, `material_equivalence` | `tracking_benchmark/data/public_gt_ray_visibility.py` | Advanced material-ray visibility and coincident material handling |
| `cotracker`, `bootstapir`, `alltracker` | `tracking_benchmark/adapters/run_rgb_tracker.py` | Native RGB inference and coordinate transforms |
| `run` | `tracking_benchmark/adapters/run_relocalization_baseline.py` | TAPNext++ / Track-On2 frame APIs |
| `install_mmcv_reference` | `tracking_benchmark/adapters/relocalization_backends.py` | Counted reference deformable attention |
| `resize_matrix`, `transform_uv`, `project` | `tracking_benchmark/core/geometry_bridge.py` | Pixel-center transforms and camera projection |
| `common_query_start`, `restore_timeline` | `tracking_benchmark/core/query_timeline.py` | Query offset and full timeline restoration |
| `campaign` | `tracking_benchmark/campaigns/run_public_gt_campaign.py` | Serialized jobs, logs, immutable attempt directories |
| `evaluate` | `tracking_benchmark/evaluation/metrics.py` | PCK, Jaccard, visibility and missing-output rules |
| `score`, `recovery_stats`, `render` | `tracking_benchmark/evaluation/evaluate_public_gt.py` | GT comparison, event diagnostics, overlays |
| `official_ajrd` | `tracking_benchmark/evaluation/evaluate_public_gt.py` | Optional upstream redetection metric |
| `official_function`, `score` | `tracking_benchmark/evaluation/vr_official_metrics.py` | Official TAP-Vid function bridge for advanced VR reports |
| `run`, `prepare_one` | `tracking_benchmark/campaigns/vr_fair_prepare.py` | Advanced bounded acquisition/render/queue creation |
| `command`, `run` | `tracking_benchmark/campaigns/vr_fair_worker.py` | Advanced campaign model dispatch and result validation |

`memory_tracking_utils.py` / `run_memory_tracker.py` concern released point
trackers (SPOT/MFTIQ/TAPTR), not the separate IWS world-memory package.
`event_diagnostics.py`, `public_gt_controls.py`, `audit_dot_cloth.py` and
`lift_cached_tracks.py` supply shared legacy helpers; they remain because maintained
adapters import them. Some standalone historical commands in these helper modules
require old local artifacts. Their presence does not make them quick-start APIs.

## Adding a tracker

1. Implement an adapter that consumes RGB and the frozen query array only. Never
   open `gt.npz` or later reference positions in inference.
2. Return full-timeline tracks/visibility with original point order. Record native
   resolution, pixel conversion, temporal context, support budget, precision,
   checkpoint/source hashes and timing scope in `run.json`.
3. Add dispatch in `run_public_gt_campaign.py`, then add the model and assets to
   `tracking_benchmark/cli.py` (`MODELS`, `ASSETS`).
4. Validate query/time restoration and compare a small development clip. Test
   missing predictions and false-hidden predictions against the scoring contract.
5. Freeze settings before running unseen heldout sources. A submitted job is not
   a completed result; verify output shapes, provenance, status and logs.

## Scope and evidence

The primary workflow evaluates 2D material-point agreement and visibility. It
provides no independent 3D or downstream manipulation validation. Depth lifting
helpers retain their historical coordinate contracts; a lifted prediction is not
3D ground truth. Dataset query subsets, visibility proxies and temporal access
must accompany any reported number. Historical SpatialTracker evidence requires
the corrected attention path, documented in
[the correction record](experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md).

[IWS is a separate project scope](IWS_SCOPE.md); its environment, simulator,
training jobs and artifacts do not participate in this workflow.
