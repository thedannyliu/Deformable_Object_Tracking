# Stronger baselines and automatic relocalization — development results

2026-10-13. H100 80GB, existing allocation 6236387; no training. Six original clips × TAPNext++/Track-On2 completed. Four single-query wiping ablations completed. ReTracker unavailable: both public checkpoint download attempts failed.

## Six-clip sparse v0 reference

PCK@4 in 256-normalized coordinates, post-query visible GT; hidden predictions still scored. Point counts pooled within each clip, clips kept separate. These original sparse labels are not the adjudicated dense wiping reference. Native model resolutions/settings differ.

| Clip | TAPNext++ | Track-On2 | Visible GT samples |
|---|---:|---:|---:|
| aloha_high_ep000_5to10 | 32.9% | 34.2% | 79 |
| rigid_patterned_tray | 55.7% | 48.9% | 131 |
| rigid_rubiks_cube | 81.3% | 94.5% | 91 |
| rigid_yellow_block | 91.7% | 58.7% | 109 |
| youtube_cloth | 64.3% | 65.1% | 642 |
| youtube_wipe_table | 2.0% | 2.0% | 49 |

## Human-adjudicated wiping p1

| Method | Frames138–198: PCK4 / false-hidden | Frames282–306: PCK4 / false-hidden |
|---|---|---|
| tapnextpp | 0.0% / 20/37 | 0.0% / 0/25 |
| trackon2 | 0.0% / 9/37 | 0.0% / 0/25 |
| auto_no_reset | 0.0% / 18/37 | 0.0% / 0/25 |
| auto_fixed | 0.0% / 18/37 | 0.0% / 0/25 |
| auto_history | 0.0% / 18/37 | 0.0% / 0/25 |
| auto_support | 0.0% / 18/37 | 0.0% / 0/25 |
| vggt_tapip3d_continuous | 0.0% / 16/37 | 0.0% / 1/25 |
| cotracker3_online | 0.0% / 37/37 | 0.0% / 25/25 |
| bootstapir | 0.0% / 37/37 | 0.0% / 25/25 |
| alltracker | 0.0% / 37/37 | 0.0% / 25/25 |

There are 37 and 25 visible GT samples respectively. TAPNext++ and Track-On2 predict all 25 late visible samples as visible, but neither localizes the reviewed material point within 4 pixels. This is not successful identity recovery. Single-query no-reset TAPNext++ is the matched control for the automatic variants; the six-clip baseline uses all original human queries.

## Candidate and intervention diagnostics

All three variants have top-5 recall@4 = 0/37 and 0/25; no accepted proposals on the reviewed visible frames. Across the entire processed clip they perform zero resets and admit zero new memories. Thus history and support variants do not exercise their intended intervention. These results do not establish that memory/topology is ineffective. At frame282, top1 error=25.86, best of top5=6.48 normalized pixels: the nearest candidate is outside the 4-pixel threshold, but this does not establish failure at every tolerance. Candidate recall includes the fixed local patch refinement/NMS and is not a pure descriptor-quality measure.

The earlier privileged frame282 restart achieved 24/24 correct+visible on frames283–306 for AllTracker/CoTracker3; that changes location and state jointly. It establishes a useful local-tracking diagnostic, not an attainable bound for the current automatic method.

## Reproduction and validity

[Protocol](PROTOCOL.md), [metrics](evaluation.json), [model/config/hash provenance](run_provenance.json), [Track-On2 backbone snapshot](backbone_provenance.json), [isolated dependency versions](dependencies.json). Source commands and failures are in local runbook stream automatic_relocalization. Raw predictions remain in results/relocalization_20261013/.

TAPNext++ upstream c2cbab81cc06092b5f05bfe2da7bfec54e2079c9; Track-On2 upstream 7672a5e5432a20930d8a9fbba3340fff383138f7. Track-On2 uses MMCV2.2.0 official grid_sample reference attention on CUDA: calls are asserted positive. A CPU bilinear-center test passes; binary CUDA-kernel parity has not been established. Do not claim official-kernel speed/score parity. Some GPU jobs overlapped; recorded wall times are provenance, not isolated speed benchmarks.

The initial fixed-matcher attempt completed inference but failed strict JSON serialization because a degenerate support affine matrix contained NaN. It is preserved under auto_fixed; v2 explicitly rejects nonfinite affine fits and reruns all three proposal variants. A synthetic regression test covers this failure. Thresholds were not tuned against GT. Failed dependency/import/download attempts and erroneous smoke query path are preserved in local logs.

No held-out result, statistical model ranking, 3D improvement, or downstream manipulation gain is established.

## Initial reviewed 16-frame windows

Same original-query predictions; anchor excluded, no oracle reset.

| Event | Method | PCK4 | Visible samples |
|---|---|---:|---:|
| aloha_high_ep000_5to10_e1 | tapnextpp | 100.0% | 16 |
| aloha_high_ep000_5to10_e1 | trackon2 | 0.0% | 16 |
| youtube_cloth_e1 | tapnextpp | 100.0% | 16 |
| youtube_cloth_e1 | trackon2 | 100.0% | 16 |
| youtube_wipe_table_e1 | tapnextpp | 0.0% | 16 |
| youtube_wipe_table_e1 | trackon2 | 0.0% | 16 |

Validation: 45 tests passed, 1 optional backend test skipped in base environment; that backend test separately passed with the isolated Track-On2 dependencies.
