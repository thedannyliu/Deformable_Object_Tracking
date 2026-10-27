# World memory experiments

The [registered plan](../../docs/experiments/2026-10-27-world-memory/PLAN_zh_TW.md)
defines E0–E6; the [execution ledger](../../docs/experiments/2026-10-27-world-memory/EXECUTION.md)
distinguishes actual completion from planned work. This package owns the new
workflow; historical tracking CLIs remain at their original paths.

Create an isolated Python3.11 environment and install the locked environment:

```sh
uv venv .venv-iws --python 3.11
UV_CACHE_DIR=results/world_memory/bootstrap/uv_cache uv pip install --python .venv-iws/bin/python -r scripts/world_memory/requirements.lock.txt --extra-index-url https://download.pytorch.org/whl/cu126/ --index-strategy unsafe-best-match
.venv-iws/bin/python -m scripts.world_memory acquire --episodes 5
```

The pinned IWS checkout must be present at `external/interactive_world_sim`, commit
`3ba69b41d070d7a56e79c287da5b24a7d90742aa`. The lock includes that editable
installation and uses repository-relative paths. No robot hardware, W&B service
or manual keyboard interaction is required. Public source licenses remain in the
external checkout. Explicit FP32 math SDPA executes every attention operation.

Run `audit` inside Slurm, then freeze and execute a manifest:

```sh
.venv-iws/bin/python -m scripts.world_memory audit --task pusht --output results/world_memory/e0/new_attempt/pusht
.venv-iws/bin/python -m scripts.world_memory plan --config configs/world_memory/pretrained.json --output results/world_memory/pretrained_v1
sbatch scripts/world_memory/run.sbatch results/world_memory/pretrained_v1/code campaign --manifest /absolute/path/to/results/world_memory/pretrained_v1/manifest.json --task pusht --stages E1a E1b E2
```

The snapshot preserves the executed package while later stages are developed.
`WORLD_MEMORY_ROOT` points its I/O and upstream imports to the original repository.
Runs are paired within task/source/seed on the same GPU worker. Complete caches
are reused only after manifest and artifact hashes match. Incomplete attempts
are retained and require explicit reconciliation or a new campaign directory.

Real-task conditioning is reconstructed from measured robot joints using the
official conversion function and independently checked URDF kinematics. It is
labelled as measured-pose conditioning, not raw action-command deployment.
RGB agreement is reported separately from physical-state accuracy.
