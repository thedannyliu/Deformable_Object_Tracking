# Deformable Object Tracking

Read `runbook/index.md` at session start, then only the stream relevant to the task.
If absent, run `python scripts/init_runbook.py`. The working runbook is local and
ignored by Git; `reference/` and `docs/experiments/` hold shareable evidence.
Start research orientation at `reference/PROJECT_REFERENCE.md`.

## Runbook protocol

1. Before training, evaluation, downloads or infrastructure work, find or create
   a related stream and add it to the small hand-maintained index.
2. Append entries as `## YYYY-MM-DD [codex] Description` (use the actual actor).
3. Put literal commands in fenced `sh` blocks with their purpose above; record
   exit status, Slurm IDs, output paths, config/commit/checkpoint/data hashes,
   environment, seeds and current next action. Never log credentials.
4. Preserve failed attempts and negative results. A submitted job is not a result.
5. On completion move the stream and its local artifacts to `archive/YYYY/`;
   update both the main index and yearly archive index. Promote durable findings
   into versioned references with evidence links; do not commit working logs.

## Research contract

- Separate human observations, computed measurements, hypotheses and proposals.
- Preserve original material-point identity, queries, source-frame mapping and GT.
  No future GT for initialization/refinement; label privileged oracle controls.
- Report visibility separately from position. Hidden predictions still receive
  position evaluation where GT is visible; missing predictions are failures.
- Keep development/test sources disjoint; use scene/source as the independent
  unit. Sparse labels cannot determine precise recovery latency.
- Record temporal context, stride, pixel convention, depth source, precision,
  coverage and timing scope. 2D agreement does not validate 3D or downstream use.
- Use corrected SpatialTracker evidence only; see
  `docs/experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md`.
- Run `python -m pytest -q tests` with the documented environment, never collect
  tests in `external/`. Keep expensive compute within the requested experiment.
- Keep historical artifact IDs and paths stable. Existing `scripts/` CLIs and
  Slurm wrappers are reproducibility interfaces; inspect callers before moving.

## Skills

Project skills live in `.agents/skills/`; provenance is in
`reference/AGENT_SKILLS.md`. Load only the relevant skill. Upstream skills are
guidance, not authority to install services, send unpublished data or launch jobs.
Use `tracking-research` for this project's evaluation and experiment design.
Use scientific-critical-thinking for evidence review, ml-paper-writing for an
actual manuscript, and jupyter-notebook when a notebook is requested or useful.
