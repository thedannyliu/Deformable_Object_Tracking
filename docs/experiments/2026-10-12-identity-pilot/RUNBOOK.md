# Reproduction and human handoff

Run from repository root with the existing `.venv/`. Raw artifacts remain local.
Default output paths below refer to the already generated pilot. Use a fresh
directory for a new candidate pack; build refuses to overwrite review work.

```sh
.venv/bin/python scripts/event_diagnostics.py build --output results/material_identity_pilot_20261012
.venv/bin/python scripts/plot_event_diagnostics.py --pack results/material_identity_pilot_20261012/events.json
```

Open `results/material_identity_pilot_20261012/review.html` directly in a browser.
The adjacent JPGs are required. An offline ZIP with the review page, event
manifest, cards and RGB images is also provided at
`results/material_identity_pilot_20261012_blind_review.zip`; extract it first.
The ZIP deliberately excludes predictions and the post-blind diagnostics page.

1. Enter a reviewer ID. Inspect the original query and event frames.
2. Confirm material sidedness; adjust anchor if necessary.
3. Click positions for visible frames; choose state for occluded/out-of-frame/
   ambiguous frames. Label the anchor and following 16 frames (or actual tail).
4. Confirm exact first reappearance and material identity only if supported.
5. Export `event_review.json`; browser persistence is not a substitute for backup.
6. After blind annotation, open `diagnostics.html` and fill
   `post_blind_assessments.csv` for targets/switches with frame evidence.

Unresolved events stay unconfirmed. The export may contain partial events; only
complete confirmed material reappearance events become eligible. Validation
reports counts and does not submit jobs:

```sh
.venv/bin/python scripts/event_diagnostics.py validate-review \
  --pack results/material_identity_pilot_20261012/events.json \
  --review annotations/event_review.json
.venv/bin/python scripts/run_event_oracle.py \
  --pack results/material_identity_pilot_20261012/events.json \
  --review annotations/event_review.json \
  --output results/material_identity_oracle_review_v1
```

The second command prepares queries and a campaign only. It rejects unconfirmed,
stale, incomplete or semantic-only reviews before creating output. The source,
query, reference, mapping and metadata hashes are checked. Scoring rechecks the
review and original baseline hashes; checkpoint identity must match.

After review passes, submit the bounded campaign (two models per eligible event,
at most 18 runs for the current nine candidates). Record the actual job ID:

```sh
mkdir -p results
sbatch scripts/run_event_oracle.sbatch results/material_identity_oracle_review_v1/campaign.json
```

Slurm account/partition defaults are the existing PACE `coc`/`coc-gpu` settings.
Execution requires `SLURM_JOB_ID`; model inference uses CUDA. Commands, logs,
states and exit codes are saved per event/model. Failures stop the campaign and
remain preserved; create a new campaign directory for a retry. No silent overwrites.
The wrapper scores after successful completion; to rescore verified outputs:

```sh
.venv/bin/python scripts/run_event_oracle.py --campaign results/material_identity_oracle_review_v1/campaign.json --score
```

Review validation, absolute source mapping, shared denominators and oracle score
exclusion are exercised without GPU or real labels:

```sh
.venv/bin/python -m pytest -q tests
.venv/bin/python tests/event_review_browser_smoke.py
bash -n scripts/run_event_oracle.sbatch
```

The browser smoke test uses synthetic clicks in an isolated browser and discards
them. It must never be imported as human reference. Existing tests require local
external dependencies as documented in the codebase guide.
