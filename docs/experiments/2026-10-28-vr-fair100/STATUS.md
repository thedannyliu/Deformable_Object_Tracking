# Completed evaluation

Completed 2026-10-29 15:41 EDT; verified 2026-10-30.

- 100/100 garment assets: 4 development + 96 held-out, balanced across four categories.
- 1200/1200 successful prediction runs: six models × 100 assets × two appearances. Each model completed 200 runs.
- Final tables include all 1152 held-out runs (96 assets × two appearances × six models).
- Completion audit verified 3000 unique files against recorded hashes and decoded all 47 frames of the final video.
- All continuation GPU jobs 6665574–6665579 and finalizer 6665580 completed with exit 0.
- Three historical time-budget failures remain preserved under `results/vr_fair100_20261028/attempt_failures/`; all were rerun successfully with the same inputs. No unresolved failures.
- Final aggregate chart and synchronized six-model video use the complete 96-asset report. Representative sample: `00881_Skirt_000071`, uniform, all 47 exported observations. Selection audit records 100% agreement for the prespecified aggregate-order comparisons; this is an outcome-selected illustration.

This completes the requested **100-asset subset**, not the full VR-Folding release. Held-out source coverage is 96/3887 (2.47%) of inventoried motion groups. Metrics use the official TAP-Vid scorer on custom synthetic RGB renders; this is not the original GarmentTracking 3D evaluation protocol.

[Two final tables](RESULTS.md) · [Final visualization](VISUALIZATION.md) · [Protocol](PROTOCOL.md) · [Completion audit](completion_audit_20261030.json)
