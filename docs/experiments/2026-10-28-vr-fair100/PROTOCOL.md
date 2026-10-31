# VR-Folding RGB: 100-asset evaluation

User-authorized expansion on2026-10-28; candidate order and cohort fixed before expansion scoring. This is a custom2Dpoint-tracking evaluation on rendered VR-Folding mesh motions. It is not reproduction of the official GarmentTracking3Dtask.

## Scope and fixed inputs

100garment assets,25per category (Tshirt,Trousers,Top,Skirt):4development assets and96held-out assets. Coverage:100/3887accessible motion groups=2.57%; scored96/3887=2.47%. The paper reports3896folding sequences; available central-directory inventory differs. This is not certified official test-split coverage. Four development sources are never counted as test examples.

Use the original seed0asset ordering and first lexical eligible motion, one motion per asset, >=32exported frames, historical27assetIDs excluded. Same RGB256x256,16first-frame material queries, source timestamps and GT for all six models. Two paired appearances (uniform/procedural material texture), native internal model settings and temporal access retained.4development+96evaluation ×2conditions ×6models=1200runs;1152are held-out runs. Previously completed pilot predictions are reused only after exact model/split/source/query/GT/RGB/metadata/prediction/run hash checks. Original pilot artifacts remain independent and unchanged.

Frozen manifest: [frozen_evaluation_plan.json](frozen_evaluation_plan.json) (original workspace: `results/vr_fair100_20261028/frozen_evaluation_plan.json`); candidate/extraction plans in the same directory. Shared source/reference cache: `data/vr_fair_20261028/`. Selection depends on metadata and reference QC only. A reference failure stops publication of that source and is recorded; there is no silent accuracy-driven replacement. Streaming source preparation and inference proceed in fixed round-robin category order.

## Official scoring versus custom data

[Official VR-Folding/GarmentTracking project](https://garment-tracking.robotflow.ai/) tracks full garment pose from point-cloud sequences. Its canonical/task-space3Dtask cannot be reproduced by treating six2Dcoordinate outputs as3Dpredictions. The [dataset card](https://huggingface.co/datasets/robotflow/vr-folding/blob/2d49d4ca4c9f7c6d8f97daedbeea99ccbb024878/README.md) documents mesh/NOCS and colored multi-view point clouds. Our camera, RGB renderer, material query subset, synthetic texture and2Dprojection references are custom and are disclosed.

Primary metrics execute the **unmodified official TAP-Vid `compute_tapvid_metrics` function** from [pinned upstream code](https://github.com/google-deepmind/tapnet/blob/c2cbab81cc06092b5f05bfe2da7bfec54e2079c9/tapnet/tapvid/evaluation_datasets.py). File SHA256:`90cd01e53e23f6d489d3a6cd840cfd93fed4c1a6f4a0dfd373933cc164f0e570`. AST loading preserves the complete function body and avoids importing unrelated TensorFlow data readers. `sample_queries_first` from that same source independently verifies the original query coordinates/times; scoring does not change inference initialization.

- Query mode:first; query format[t,y,x], tracks[x,y], arrays[B,N,T,2]. Exclude query frame; normalize coordinates to256x256.
- Main table:Average Jaccard(AJ), average points within1/2/4/8/16pixels(delta average), occlusion accuracy(OA), separately for uniform/textured input.
- GT-visible positions are scored even if predicted hidden. Missing/nonfinite coordinates are incorrect, never removed from position denominators.
- Fully labeled references pass original trajectory arrays directly to the official scorer. If visibility/position labels are unknown, the official scorer has no native validity-mask argument. Our explicitly labeled adapter packs only valid post-query samples into two-frame scoring tracks and calls the same unmodified function. OA uses known visibility; AJ/PCK use known visibility and available visible positions. No unknown is relabeled hidden. This mask adaptation is not claimed to be the native dense-data official protocol.
- The previous custom scorer is an independent parity check, not the source of primary metrics. All primary values are assigned from upstream outputs. Tests cover complete and masked reference paths, strict thresholds, predicted-hidden errors and missing predictions.
- Compute each video’s metric, then average over assets. With24evaluation assets/category, equal-category macro equals the standard unweighted video mean. Bootstrap paired assets within category2000times,seed0; frames/queries/appearances are not independent units.

Second table contains custom diagnostics: >=16pixel displacement PCK4; first5known-visible exports after>=3known-hidden in-frame exports, position PCK4 and correct+visible4; texture delta effect with descriptive95%asset CI. These are **additional diagnostics**, not official TAP-Vid/GarmentTracking benchmark metrics. Unknown/out-of-frame samples break reappearance events; report supporting asset/event/sample counts. No-event=N/A.

## Models and execution

CoTracker3online/AllTracker: native window lookahead; TAPNext++/Track-On-R/TAPTRv3R18: released causal paths; BootsTAPIR: full-video offline. Native support grids/resolutions/precision remain recorded. TAPTR global matching is TODO in the released streaming code. This compares released systems, not isolated architecture or equal compute. Model-specific run records retain checkpoint hashes, strict loading, actual attention-operation audits, versions, seeds and hardware.

Six GPU workers; newly submitted followups limited3h30min, worker budget3h20min. Existing H200 runs AllTracker only after its pilot process finishes. CPU rendering uses4workers and overlaps inference. Estimated2–4hours from expansion startup, subject to measured progress; not a guarantee. Failure attempts remain recorded. A submission is not a completed result.

## Joint visualization fixed selection rule

Produce aggregate uniform/textured delta-average chart with asset confidence intervals, plus a synchronized six-panel movie of one uniform-appearance held-out source. Candidate selection uses only completed common-cohort outputs after scoring: require at least median model spread and>=80%pairwise ranking agreement with aggregate uniform scores for model pairs separated by>=2percentage points. Among eligible sources choose minimum mean absolute difference from the six aggregate scores, then larger spread, then lexical sourceID. If none qualify, use maximum rank agreement then the same distance/tie rule, explicitly marked fallback. Save every candidate’s statistics in selection.json.

This is an outcome-selected illustration, not independent evidence or a replacement for the aggregate tables. All panels use identical RGB/query IDs/timestamps and show visible GT rings, predicted-visible squares and predicted-hidden crosses; hidden coordinates are not concealed. Provide the full clip at8exported observations/sec(display only, not capture FPS), plus fixed start/one-third/two-thirds/end snapshots. No hand-picked successful time window. A partial balanced preview is labeled and replaced by the full96asset visualization when complete.

## Outputs

`RESULTS.md`:two compact tables; `results.json` and `per_asset_metrics.csv`:metrics/provenance. `VISUALIZATION.md`:aggregate figure, six-model video, snapshots and selection audit. Working artifacts and failure logs are under `results/vr_fair100_20261028/`. Original design details remain in [pilot protocol](../2026-10-28-vr-fair/PROTOCOL.md).
