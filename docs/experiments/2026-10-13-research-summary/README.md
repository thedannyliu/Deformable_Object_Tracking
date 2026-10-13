# Consolidated research evidence

[Completed results and research insights (Traditional Chinese)](../../../reference/RESEARCH_RESULTS_zh_TW.md)
combines public-GT baselines, the released custom4 verifier, source confidence
intervals, original six-clip sparse micro scores, dense wiping references,
privileged resets, candidate failures and separate in-flight status.

[results_snapshot.json](results_snapshot.json) is a compact measured snapshot with
source SHA-256 fingerprints, generator hash, timestamp and exact denominators.
It never promotes an unfinished pipeline to completed benchmark statistics.
Repeated images/GT rows and corrected versions do not add independent sources.

Regenerate from local completed artifacts:

```sh
.venv/bin/python scripts/update_research_results.py
```

The bounded watch mode updates local tables and completed paired effects only;
it never launches GPU jobs, selects sources by scores or commits/pushes Git.
Interpretation remains subject to the original reference/temporal/visibility
contracts; synthetic cue experiments do not certify real-world transfer or 3D.
