# Research memory system

This project follows the user's plain-Markdown, manually indexed runbook design.
The working directory is **`runbook/` at the repository root**, ignored by Git.
It is project-local so both agents and the researcher can find it without global
machine configuration. Its references point to the versioned `reference/` folder.
The repository does not assume that this scratch filesystem is backed up; include
the working runbook in your normal backup process.

```text
runbook/
  index.md                 # small manifest; read on session start
  templates.sh             # command patterns, no automatic submissions
  references/              # links to canonical versioned project references
  streams/                 # active notes and adjacent per-stream artifacts
  archive/YYYY/index.md    # completed streams and one-line outcomes
```

Initialize after cloning with `python scripts/init_runbook.py`. It creates only
missing files and never overwrites working notes. `AGENTS.md` and `CLAUDE.md`
contain the shared protocol. No global agent instructions are changed.

## A stream

Use one file per investigation, with Status, Started, Updated, Repo, Description,
current decision and next action at the top. Add entries:

````markdown
## 2026-10-12 [codex] Verify query timeline

Purpose and exact inputs; config/commit/checkpoint/data hashes where relevant.

```sh
.venv/bin/python -m pytest -q tests/test_query_timeline.py
```

Outcome: exit status and artifact paths. Record a real job ID only after submission.
Next action: what a new session can do without reconstructing the chat.
````

For compute runs include node/GPU, seeds, environment, logs, scheduler status,
metrics, failures and reproduction command. Submitted/running/completed/validated
are different states. Keep secrets out. Avoid copying large raw logs into Markdown;
link adjacent artifacts and summarize the relevant failure.

## Keep it small

The index lists active streams, canonical references, recently completed streams
and archive-year indexes. When complete, move the stream and related artifacts to
`archive/YYYY/` and update both indexes. Correct relative links after moving.
When a stream grows unwieldy, keep current state at the top and move older entries
to an indexed cold log. Historical September experiment logs stay in
`docs/experiments/` as versioned evidence; don't pretend they are new active work.

Durable findings belong in `reference/` or a dated `docs/experiments/` package,
linked from the runbook. The working log itself stays untracked. This lets a fresh
clone recover the protocol and research conclusions without publishing scratch
state or depending on the original machine's `~/code` path.
