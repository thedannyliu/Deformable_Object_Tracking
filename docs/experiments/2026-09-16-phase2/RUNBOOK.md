# Phase-two reproduction

Run from the repository root. Use the already pinned external sources/checkpoints and the two existing environments. Large data and media are excluded from Git; compact scores, protocol, provenance and scripts are tracked. Completed outputs are cached; use a new output namespace when changing an inference protocol.

```bash
# First gate the ten downloaded DOT scenes.
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/audit_dot_phase2.py

# After the gate: official/corner ablation and the separately declared P2b.
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/run_dot_phase2_cpu.py
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/run_dot_phase2_cpu.py --extra-contour

# Run GPU stages sequentially, with scheduler dependencies in production.
sbatch --mem=24G scripts/run_3d_gpu.sbatch .venv/bin/python scripts/run_depth_phase2.py
sbatch --mem=24G scripts/run_3d_gpu.sbatch .venv/bin/python scripts/run_depth_native_init.py
# Requires completed DOT preparation; uses the accepted-scene list.
sbatch --mem=24G scripts/run_3d_gpu.sbatch .venv/bin/python scripts/run_dot_phase2_gpu.py

# After all inference: evaluators, 30 videos, plots, source/input records and counts.
sbatch scripts/run_3d_cpu.sbatch .venv-trackdeform/bin/python scripts/finalize_phase2.py

.venv/bin/python -m pytest -q tests/test_material_metrics.py tests/test_depth_interventions.py tests/test_lifting.py tests/test_3d_metrics.py
```

Output roots: `results/3d_audit_phase2/depth/` and `results/3d_audit_phase2/dot/`. The HTML review index is `results/3d_audit_phase2/index.html`. `completion.json` checks 80 controlled-depth predictions, 40 practical-initialization predictions, 20 graph predictions, 24 DOT neural predictions and 30 video frame counts. Two clean-GPU replay outputs are extra checks, not extra benchmark samples.

P0 conditions with explicit GT initialization are diagnostic privileges. P0b native-input initialization is a separate adaptive control. P2b erosion removal is post hoc and retains original initialization. DOT masks/depth originate from reference meshes; scores are not sensor-depth deployment claims. EPE is conditional on finite output; PCK retains missing points as failures. Shared-finite EPE is secondary and cannot replace coverage-sensitive scores. See `PROTOCOL.md`, `EXECUTION_LOG.md` and `FINDINGS.md` before interpreting the tables.
