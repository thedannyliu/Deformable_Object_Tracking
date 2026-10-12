# Repository reorganization validation — 2026-10-12

- Existing suite: `.venv/bin/python -m pytest -q tests` — **23 passed**, 93.35 s.
- Added `pytest.ini` scopes default collection to `tests/`; external repository tests remain separate. Default `pytest --collect-only -q` collected exactly 23 tests.
- Runbook initialization: isolated temporary directory; preserves edited files on a second call; all canonical-reference links resolve.
- Project skill: official skill-creator `quick_validate.py` passed.
- Pinned upstream skills: all **74 file SHA-256 values** verified against the local lock.
- Drive: seven document text snapshots, 90 remote MP4 metadata entries, 48 PPT mappings.
- Parsed local/Drive video indexes equal; **90/90 local source MP4 hashes match** the Drive CSV; remote binaries were not downloaded.
- New document links checked; no broken local targets. Existing artifact-heavy historical links are retained separately.
- `python -m compileall -q scripts/init_runbook.py`, `bash -n runbook/templates.sh`, `git diff --check` passed.
- Source-preserving whitespace: `.gitattributes` excludes unchanged upstream skills and extracted source text from whitespace lint; project-authored files retain normal checks.
- Working runbook is Git-ignored; raw data, checkpoints, external repos, results and annotations remain outside Git.

No tracking adapters or score formulas changed. No new model inference/training,
clean-machine installation, full presentation rendering or visual re-review of
remote videos was performed. Human observations and research proposals are
labelled separately from historical computed evidence.
