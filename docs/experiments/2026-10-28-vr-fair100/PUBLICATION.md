# Published VR-Folding result package

This package publishes the completed 100-asset campaign, audited on 2026-10-30.
Four assets were development-only; the tables score 96 held-out assets, balanced
across Tshirt, Trousers, Top and Skirt. Six released trackers × two appearances ×
100 assets produced 1,200 completed runs; 1,152 held-out runs enter the report.

## Reading order

- [Two result tables](RESULTS.md): overall tracking and hard cases.
- [Protocol](PROTOCOL.md): custom rendering, fixed queries, split and metric definitions.
- [Figures, synchronized video and selection rule](VISUALIZATION.md).
- [Per-asset metrics](per_asset_metrics.csv): original exported diagnostics and hashes.
- [Per-asset official metrics](per_asset_official_metrics.csv): the same rows augmented
  with official Average Jaccard and the recorded scorer adapter from saved scores.
- [Machine-readable summary and intervals](results.json).
- [Cohort](COHORT.json) and [full frozen plan](frozen_evaluation_plan.json).
- [Original completion audit](completion_audit_20261030.json) and
  [publication consistency audit](publication_audit.json).
- [SHA256 checksums](SHA256SUMS) for package files, excluding the checksum file itself.

The publication audit matches the 1,152 original CSV rows to saved official score
and job records, checks cohort/plan/source fingerprints, recomputes primary
aggregate means, and checks all 36 primary table cells. It does not rerun inference
or change the original predictions, GT, queries, split, or scores. The original
CSV and summary remain unchanged. The augmented CSV only adds fields read from
those saved official scores.

## Scope and artifacts

These are official TAP-Vid metrics on a custom 2D RGB rendering of a VR-Folding
subset. They are not the original GarmentTracking 3D benchmark or full-release
results. Temporal access differs across systems. Texture effects and recovery
diagnostics follow the fixed protocol; they do not isolate a memory mechanism.

The video is an explicitly outcome-selected illustration with identical frames
and query IDs across six panels. It uses all 47 exported observations of the
selected sample, played at 8 observations/sec; this is not capture frame rate.

Small visual artifacts are copied unchanged into `assets/`, so GitHub links work
without the local `results/` tree. Original metadata retains historical workspace
paths as provenance. Raw source data, checkpoints, full predictions and attempt
logs remain in the local `data/` and `results/` paths documented by the protocol.
Those large artifacts are not bundled in this Git package. IWS is independent and
outside this evaluation.

To verify the published package, from this directory:

```sh
sha256sum -c SHA256SUMS
```
