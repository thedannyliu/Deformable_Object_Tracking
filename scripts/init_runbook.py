"""Create a local, Git-ignored research runbook without overwriting existing notes."""
import argparse
from datetime import date
from pathlib import Path
import os


def initialize(root: Path) -> list[Path]:
    repo = Path(__file__).resolve().parents[1]
    today = date.today().isoformat()
    year = today[:4]
    created = []
    for directory in (root / 'streams', root / 'references', root / 'archive' / year):
        directory.mkdir(parents=True, exist_ok=True)
    files = {
        root / 'index.md': f'''# Deformable Object Tracking — Runbook

Local working memory; not tracked by Git. Commands: [templates.sh](templates.sh).

## Global Rules

- Preserve GT/query identity and source frames; label oracles and invalid runs.
- Log real commands, jobs, hashes, failures and next actions; never credentials.
- Separate observation, measurement and hypothesis; read the relevant stream only.

## Active Streams

| Stream | Started | Updated | Repo | Description |
|---|---|---|---|---|
| [Tracking diagnostics](streams/tracking_diagnostics.md) | {today} | {today} | Deformable_Object_Tracking | Query identity, stationary tracks and event annotation |

## References

- [Project reference](references/PROJECT_REFERENCE.md) — scope, evidence, Drive and next steps.
- [Research protocol](references/RESEARCH_PROTOCOL.md) — evaluation and scaling.
- [Six-video insights](references/SIX_VIDEO_INSIGHTS_zh_TW.md) — human observations.

## Recently Completed

No local streams archived yet. Historical experiments live in repository docs/experiments/.

## Archive Indexes

- [{year}](archive/{year}/index.md)
''',
        root / 'streams' / 'tracking_diagnostics.md': f'''# Tracking diagnostics

- **Status:** planned
- **Started:** {today}
- **Updated:** {today}
- **Repo:** Deformable_Object_Tracking
- **Description:** Resolve query placement, source-frame alignment and material identity
  before expanding the dataset or testing inference refinement.

## Current state

Six development clips and four-model qualitative observations are catalogued in
`reference/SIX_VIDEO_INSIGHTS_zh_TW.md`; historical computed results remain separate.
No new diagnostic inference has been launched by runbook initialization.

## Next action

Map semantic observations to point IDs, then inspect tray/towel initial queries
and raw coordinates vs rendered overlays around motion onset. Wiping begins at
source frame 102. Preserve v0 annotations and label unresolved identity ambiguous.

## Correctness contract

Follow `reference/RESEARCH_PROTOCOL.md`. Any annotation changes become a separately
versioned, blinded adjudication; do not tune queries against model outcomes.
''',
        root / 'archive' / year / 'index.md': f'''# {year} archive

| Stream | Period | Outcome |
|---|---|---|
''',
        root / 'templates.sh': '''#!/usr/bin/env bash
# Copy/adapt commands deliberately; executing this file submits no jobs.
# Run from the repository root and record commands/outcomes in a stream.
#
# .venv/bin/python -m pytest -q tests
# .venv/bin/python scripts/validate_annotation_exports.py --clip rigid_yellow_block --annotator annotator_A
# mkdir -p results
# sbatch scripts/run_rgb_tracker.sbatch cotracker3_online rigid_yellow_block
# sacct -j JOB_ID --format=JobID,State,ExitCode,Elapsed,NodeList
# .venv/bin/python scripts/compare_models.py --manifest results/tracker_comparison_jobs.json
# git rev-parse HEAD
# sha256sum PATH_TO_CHECKPOINT PATH_TO_REFERENCE
''',
    }
    for path, content in files.items():
        try:
            with path.open('x') as handle:
                handle.write(content)
            created.append(path)
        except FileExistsError:
            pass
    for name in ('PROJECT_REFERENCE.md', 'RESEARCH_PROTOCOL.md', 'SIX_VIDEO_INSIGHTS_zh_TW.md'):
        link = root / 'references' / name
        if not os.path.lexists(link):
            link.symlink_to(os.path.relpath(repo / 'reference' / name, link.parent))
            created.append(link)
    return created


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1] / 'runbook')
    args = parser.parse_args()
    for path in initialize(args.root.resolve()):
        print(f'Created {path}')


if __name__ == '__main__':
    main()
