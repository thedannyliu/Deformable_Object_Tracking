# VR-Folding evaluation protocol

The benchmark measures 2D material-point tracking on RGB renders of folding cloth. It uses four garment categories with 25 assets each. One garment per category is reserved for development. Each of the 96 held-out garments has one motion rendered with uniform and textured fabric, giving 192 evaluation clips. Both appearances share the camera, mesh trajectory and point identities.

The [frozen plan](frozen_evaluation_plan.json) fixes source groups and frames. Sixteen spatially distributed mesh vertices visible in the first frame define the queries. Ground truth comes from projecting each vertex into a fixed camera and computing visibility by ray tests against the moving mesh. The [reference preparation code](../../../tracking_benchmark/campaigns/vr_fair_prepare.py) generates these projections.

Metrics use the pinned [TAP-Vid scorer](../../../tracking_benchmark/evaluation/vr_official_metrics.py), exclude the query frame and normalize coordinates to 256×256. Average Jaccard scores position and visibility jointly. Large motion requires at least 16 pixels of displacement from the initial query. Return PCK@4 measures position error below four pixels on the first five consecutive visible frames after at least three known, in-frame hidden frames. Correct-visible returns additionally require a visible prediction.

[Training Table 3](../../../experiments/cloth_training/README.md) averages per-garment scores within category, weights categories equally, then averages appearances. The [reference scores](per_asset_metrics.csv) and [input hashes](../2026-12-17-vr-fair100-ditalltracker/input_hashes.csv) are used to verify rebuilt inputs.
