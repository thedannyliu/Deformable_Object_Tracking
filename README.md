# Deformable Object Tracking

Research on persistent **material-point identity** through motion, occlusion,
folding and reappearance, and its role in deformable-object manipulation.
Originally developed as the μ₀ cloth tracking audit.

## Start here

- [研究整合參考 / Project reference](reference/PROJECT_REFERENCE.md) — scope, evidence and next decisions.
- [六部影片 insights](reference/SIX_VIDEO_INSIGHTS_zh_TW.md) — detailed human review, separated from measured results.
- [Drive materials](reference/DRIVE_SYNC.md) — presentations, literature review and video manifest.
- [Codebase guide](docs/CODEBASE.md) — data → inference → scoring → reports.
- [Research protocol](reference/RESEARCH_PROTOCOL.md) — controls, identity, coverage and held-out evaluation.
- [Research memory](docs/RESEARCH_MEMORY.md) · [Agent skills](reference/AGENT_SKILLS.md).

## Current evidence

[Material identity pilot](docs/experiments/2026-10-12-identity-pilot/RESULTS.md):
Human event review, dense wiping follow-up labels and privileged requery controls
are completed. The [late wiping restart](docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md)
tracks24/24 moving frames with both local trackers; this uses future GT and is not
an automatic recovery result.

Six development videos: three deformable and three rigid controls, 23 human queries.
The [six-clip audit](docs/Six_Clip_Comparison_Results_zh.md) contains 42 scored settings
and six unscored automatic-query runs. The [corrected L40S campaign](docs/experiments/2026-09-17-l40s/RESULTS.md)
contains 72 valid inference runs. No downstream world-model gain is established.

**Use corrected SpatialTracker results only:** [attention validity correction](docs/experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md).
The six clips are exploratory, single-annotator sparse 2D evidence; rigid/deformable
conditions are not matched. Qualitative ratings are not accuracy measurements.

[Measured results and research insights](reference/RESEARCH_RESULTS_zh_TW.md):
completed benchmarks, confidence intervals, six-clip diagnostics, oracle controls
and separate execution status; regenerated from fingerprinted evidence.

[Public-GT scaling](reference/PUBLIC_GT_RESEARCH_INSIGHTS_zh_TW.md):288 four-baseline
runs completed across DOT, RoboTAP and a new VR-Folding render. Matched controls and corrected material-ray VR inference are complete; the
released CNN verifier completed72clips; matching DINOv3 inference/scoring completed144runs; overlays are generating on H100.
Paired material-texture/repeated-update controls are running on an additional user-authorized H200;
see [protocol](docs/experiments/2026-10-13-material-cues/PROTOCOL.md). These are custom query subsets, not official full benchmarks.

## Workspace

| Path | Role |
|---|---|
| `reference/` | Canonical research documents and source manifests |
| `docs/experiments/` | Dated protocols, results and historical execution evidence |
| `scripts/`, `tests/`, `configs/` | Stable research harness, checks and configurations |
| `.agents/skills/` | Pinned upstream skills and project-specific evaluation guidance |
| `runbook/` | Local working memory, ignored by Git |
| `data/`, `annotations/`, `checkpoints/`, `external/`, `results/` | Local artifacts, ignored by Git |

```sh
python scripts/init_runbook.py
.venv/bin/python -m pytest -q tests
```

Environment setup and artifact requirements are in the [codebase guide](docs/CODEBASE.md).
Agent session rules: [AGENTS.md](AGENTS.md). Full historical artifact links:
[legacy overview](docs/LEGACY_OVERVIEW.md).

[Repository](https://github.com/thedannyliu/Deformable_Object_Tracking) ·
[Shared Drive materials](https://drive.google.com/drive/folders/1aU_TGr2D_AkkfE7YCJfBispyp5XxL5Hw)

Project branding is updated; historical artifact IDs and the existing workspace
path remain stable for reproducibility. Dataset/model/third-party skill licenses
remain their authors’ licenses.
