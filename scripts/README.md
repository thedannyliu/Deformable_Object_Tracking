# Tracking scripts

Start with `python scripts/tracking.py --help`.

| Task | Entry point |
|---|---|
| Setup | `bash scripts/setup_tracking.sh` |
| Prepare DOT / RoboTAP / VR | `tracking.py data` |
| Validate plan | `tracking.py benchmark --dry-run` |
| Run benchmark | `tracking.py benchmark` |
| Score and render | `tracking.py eval --overlays` |
| Download official RoboTAP split0 | `download_robotap_shard.py` |
| Advanced VR campaigns | `vr_fair_prepare.py`, `vr_fair_worker.py`, `vr_fair_report.py` |

See [usage](../docs/USAGE.md) and [key functions](../docs/CODEBASE.md).
Advanced campaign helpers retain original paths for reproduction; the team CLI
owns the portable workflow. IWS/world-memory is outside this release.
