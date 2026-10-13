# Frame282 privileged restart

Completed: see [results](LATE_REQUERY_RESULTS_zh_TW.md).

User authorized this experiment after both wiping follow-up windows were reviewed.
Slurm **6229613**: two runs, AllTracker and CoTracker3, one L40S, 8 CPUs, 64 GiB,
30-minute bound. Submission is not a result; consult job/campaign state for outcome.

Hypothesis: supplying the correct material location at a later reviewed visible
frame can restore short-term tracking after the earlier trajectory has failed.
A failure even with this privileged restart motivates examining matching under
current appearance/motion. Success does not prove any isolated memory mechanism
or automatic reidentification method.

The supplied anchor is **prepared frame282** of youtube_wipe_table, point p1,
with the unchanged human through-thickness coordinates in followup_review (2).json.
This is a **fresh model restart**, not an in-place correction preserving the
frame120 model state. Frame282 is not asserted to be exact first reappearance.

All models run through the original final frame392. Score **283–306** only, the
same24 reviewed visible frames for every condition; exclude the supplied282.
Conditions: original cached baseline, uninterrupted frame120 restart, new282
restart, and constant282 position with always-visible prediction. No further
reset or future labels enter inference. Report location and visibility separately.

Use checkpoint/configuration parity, source/annotation/RGB/prediction hashes,
absolute timelines and prequery masking. Three model conditions share clip end;
start/history differ, and the original baseline has a different query set. This
is one development clip/point and one reviewer, with no independent replication.
No full-clip claim or generalization claim follows from24scored frames.

```sh
.venv/bin/python scripts/run_late_requery.py --output results/material_identity_late_requery_v1
sbatch --job-name=late-requery --account=coc --qos=coc-ice --partition=coc-gpu \
  --gres=gpu:l40s:1 --cpus-per-task=8 --mem=64G --time=00:30:00 \
  --output=results/late-requery-%j.log \
  --wrap='.venv/bin/python scripts/run_late_requery.py --campaign results/material_identity_late_requery_v1/campaign.json --execute --score'
```

Local campaign.json contains literal commands and fingerprints. The runner scores
after successful inference, writes comparison.json, and retains failed attempts.
No mutation or restart of an existing campaign is allowed. Tests exercise anchor
exclusion, identical24-frame denominator, missing positions and prequery masking.
