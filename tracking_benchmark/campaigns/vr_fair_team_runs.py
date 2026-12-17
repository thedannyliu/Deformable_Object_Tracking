"""Danny's VR-Folding team runs as comparison rows, rescored with the benchmark scorer.

The runs are listed in docs/experiments/2026-12-17-vr-fair100-ditalltracker/team_runs.json, with the
values of the team table. Their saved per-clip predictions live in data/vr_fair_20261028/team_runs/<id>/
(git-ignored; one .npz per clip, tracks/visible/point_ids). This script

  1. --import: copies them there from the source folders named in team_runs.json (PACE ICE shared
     storage; run once, then move data/vr_fair_20261028/ with the rest of the repo);
  2. scores every clip with vr_fair_report.score_arrays against data/vr_fair_20261028/prepared, after
     checking each clip's rgb/gt/query SHA256 against input_hashes.csv;
  3. checks the four table columns of every run against team_runs.json (summarised by
     vr_fair_score_extra.summarize, the same function used for DiTallTracker), and
  4. writes team_runs_per_clip.csv next to team_runs.json, which vr_fair_score_extra reads (committed,
     so the comparison rows work without the predictions).

    python -m tracking_benchmark.campaigns.vr_fair_team_runs --import   # once, on PACE ICE
    python -m tracking_benchmark.campaigns.vr_fair_team_runs            # rescore and check anywhere
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import shutil

import numpy as np

from tracking_benchmark.campaigns.vr_fair_report import score_arrays
from tracking_benchmark.campaigns.vr_fair_score_extra import (CONDITIONS, METRICS, TEAM_COLUMNS, TEAM_PER_CLIP,
                                                              TEAM_RUNS, category, reference_inputs, summarize)
from tracking_benchmark.campaigns.vr_fair_worker import ROOT, sha

DATA = ROOT / 'data/vr_fair_20261028'
COUNTS = ['moving_count', 'reappearance_count']


def import_runs(runs):
    """Copy each run's evaluation .npz files (one per clip) into DATA/team_runs/<id>/."""
    root = Path(json.loads(TEAM_RUNS.read_text())['source_root'])
    for run in runs:
        source, dest = root / run['source'], DATA / 'team_runs' / run['id']
        files = sorted(source.glob('*_*.npz'))
        assert len(files) == 192, f"{source}: expected 192 clip predictions, found {len(files)}"
        dest.mkdir(parents=True, exist_ok=True)
        for f in files:
            shutil.copy2(f, dest / f.name)
        print(f"imported {run['id']}: {len(files)} clips from {source}", flush=True)


def score_run(run, reference):
    rows = []
    for npz in sorted((DATA / 'team_runs' / run['id']).glob('*.npz')):
        clip = DATA / 'prepared' / npz.stem
        condition, group = npz.stem.split('_', 1)
        ref = reference[group, condition]
        for name, key in [('rgb.npy', 'rgb_sha256'), ('gt.npz', 'gt_sha256'), ('queries.json', 'query_sha256')]:
            assert sha(clip / name) == ref[key], f'{clip / name} differs from input_hashes.csv'
        gt, pred = np.load(clip / 'gt.npz'), np.load(npz)
        meta = json.loads((clip / 'metadata.json').read_text())
        queries = json.loads((clip / 'queries.json').read_text())
        q = np.array([[x['frame_id'], x['x'], x['y']] for x in queries])
        assert list(map(str, pred['point_ids'])) == list(map(str, gt['point_ids'])), npz
        m = score_arrays(gt, pred, q, meta['working_wh'])
        rows.append(dict(run=run['id'], clip=npz.stem, group=group, category=category(group), condition=condition,
                         **{k: m[k] for k in METRICS + COUNTS},
                         predictions_sha256=hashlib.sha256(npz.read_bytes()).hexdigest(),
                         gt_sha256=ref['gt_sha256'], query_sha256=ref['query_sha256']))
    assert len(rows) == 192, f"{run['id']}: {len(rows)} clips scored; run with --import first"
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--import', dest='do_import', action='store_true',
                   help='copy the predictions from source_root first (PACE ICE only)')
    p.add_argument('--runs', nargs='+', help='only these run ids')
    a = p.parse_args()
    runs = [r for r in json.loads(TEAM_RUNS.read_text())['runs'] if not a.runs or r['id'] in a.runs]
    if a.do_import:
        import_runs(runs)
    reference = reference_inputs()
    all_rows, failed = [], []
    for run in runs:
        rows = score_run(run, reference)
        per_asset = {(r['group'], r['condition']): r for r in rows}
        groups = sorted({r['group'] for r in rows})
        assert all((g, c) in per_asset for g in groups for c in CONDITIONS)
        summary = summarize(per_asset, groups)
        got = {f'mean_{k}': round(100 * summary[f'mean_{k}'], 2) for _, k in TEAM_COLUMNS}
        ok = all(abs(got[k] - v) < 0.006 for k, v in run['expected'].items())
        failed += [] if ok else [run['id']]
        print(f"{run['id']:22s} {'matches' if ok else 'DIFFERS FROM'} the team table: "
              + ', '.join(f'{name} {got["mean_" + k]:.2f} (table {run["expected"]["mean_" + k]:.2f})'
                          for name, k in TEAM_COLUMNS), flush=True)
        all_rows += rows
    if not a.runs:  # the committed file always holds every run
        with TEAM_PER_CLIP.open('w') as f:
            w = csv.DictWriter(f, list(all_rows[0]), lineterminator='\n'); w.writeheader()
            w.writerows({k: ('' if v is None else v) for k, v in r.items()} for r in all_rows)
        print(f'wrote {TEAM_PER_CLIP.relative_to(ROOT)} ({len(all_rows)} rows)')
    if failed:
        raise SystemExit(f'Not reproduced: {failed}')


if __name__ == '__main__':
    main()
