# Evaluate a DiTallTracker checkpoint

The benchmark uses 96 held-out garments, two appearances and 16 fixed material-point queries per render. The [input hashes](input_hashes.csv) identify the RGB, GT and queries for each render. The [per-clip scores](team_runs_per_clip.csv) and [reference configurations](team_runs.json) provide the comparison rows used by the evaluator.

From the repository root:

1. Prepare the clips using the [rebuild job](../../../tracking_benchmark/campaigns/vr_fair_rebuild.sbatch) and [preparation requirements](../../../requirements-vr-prep.txt), or [restore the archived clips](../../../migration/README.md) if you have access.
2. Set checkpoint paths in the [model configuration](../../../configs/ditalltracker_models.json).
3. Run the [GPU evaluation](../../../models/DiTallTracker/README.md#evaluate-on-vr-folding). It verifies input hashes, runs tracking and writes scores under `results/vr_fair100_rebuild/extra_report/`.

The 256 px setting evaluates at the native image resolution. The 512 px setting upsamples the same clips. Both use four refinement iterations and a visibility × confidence threshold of 0.6.
