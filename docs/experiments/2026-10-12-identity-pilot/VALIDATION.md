# Validation — 2026-10-12

- `.venv/bin/python -m pytest -q tests`: **37 passed**, 96.92 s.
- After tightening adapter provenance/settings checks, focused event tests:
  **14 passed**, 0.06 s. Synthetic oracle preparation/scoring verifies absolute
  frame 120, exclusion of the anchor, hidden-coordinate scoring, missing-as-failure,
  and changed-review rejection. No synthetic labels were saved as research GT.
- Browser smoke: 12 events, coordinate clicks, state changes, confirmation
  invalidation, export/import, persistence, stale-pack rejection and wiping's
  frame-102 query passed. Isolated browser labels were discarded.
- First browser-test attempt failed because uploading the same filename twice
  did not trigger a change event. The stale-pack test now uses a distinct filename
  and waits for the dialog event, rather than assuming an arbitrary delay.
- Real candidate pack: **24/24** structural baseline checks pass;
  **12 candidates**, all human-review status **pending**.
- Real-pack CLI gate: unconfirmed synthetic review rejected before campaign/output
  creation. No Slurm submission or model inference occurred.
- Offline ZIP: every required RGB image exists, CRC checks pass, and model
  predictions/diagnostics are excluded. Size approximately **58.36 MiB**.
- Diagnostic plot visually inspected; image axes fixed to working dimensions so
  off-image predictions cannot change panel framing.
- Pilot document links, Python compilation and Slurm shell syntax pass.

Limitations: no real reviewed oracle inference has been run, no human identity
switches adjudicated, no exact event timing/latency established, no clean-machine
environment reconstruction attempted. The GPU runner reuses existing model
adapters; its actual model execution remains to be validated after human review.
