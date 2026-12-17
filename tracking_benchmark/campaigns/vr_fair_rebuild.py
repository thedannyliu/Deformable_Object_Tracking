"""Rebuild the published 100-asset VR-Folding cohort on a new machine and queue model runs on it.

Uses only files committed to git plus the public dataset:
  * docs/experiments/2026-10-28-vr-fair100/frozen_evaluation_plan.json names every asset, frame and
    ZIP member (disk, offset, CRC), so the original 3887-group inventory and pilot run are not needed;
  * the ZIP-part list is fetched from the dataset's pinned Hugging Face revision;
  * rendering, queries and references come from the unchanged vr_fair_prepare.prepare_one.

Every prepared clip's gt.npz and queries.json SHA256 is compared with the published
per_asset_metrics.csv, and so are three model-independent GT counts from the same CSV (scored
positions, large-motion samples, reappearance events). The published package has no hash for the
model input, so rgb.npy (and gt/queries again) is also compared with INPUT_HASHES, the hashes of the
clips that Danny's published and later team runs used. Only clips matching both (and the four
development clips, if their RGB matches) are queued, so scores stay comparable with every table.

Fastest route on a new machine: copy the prepared clips instead of re-rendering them
(data/vr_fair_20261028/prepared and quality/, 1.6 GB; see the README in the INPUT_HASHES folder),
then queue with --enqueue-only, which needs no network and no numpy 1.26.

Run in the environment of requirements-vr-prep.txt: the published hashes need numpy 1.26
(numpy 2.x gives bitwise-different query coordinates). CPU only; ~2-3 min per asset per worker.

    python -m tracking_benchmark.campaigns.vr_fair_rebuild --limit 8          # first 2 assets per category
    python -m tracking_benchmark.campaigns.vr_fair_rebuild                    # all 100
    python -m tracking_benchmark.campaigns.vr_fair_rebuild --enqueue-only     # queue copied/prepared clips
"""
import os
for _name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS']:
    os.environ.setdefault(_name, '1')  # one process per asset; thread pools per process exhaust login nodes
import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import json
from pathlib import Path
import re
import shutil
import time

from tracking_benchmark.campaigns.vr_fair_prepare import REVISION, extract, prepare_one
from tracking_benchmark.campaigns.vr_fair_worker import ROOT, MODELS, sha, write
from tracking_benchmark.core.extra_models import load_extra_models

PACKAGE = ROOT / 'docs/experiments/2026-10-28-vr-fair100'
PLAN = PACKAGE / 'frozen_evaluation_plan.json'
PLAN_SHA256 = 'b59f866c39e3f1d8ba2beff44273426d85ff04b17cfed2256ac8c7d67a02ddd6'  # COHORT.json plan_sha256
PUBLISHED = PACKAGE / 'per_asset_metrics.csv'
# rgb/gt/query SHA256 of all 200 prepared clips, as used by the published and team runs.
INPUT_HASHES = ROOT / 'docs/experiments/2026-12-17-vr-fair100-ditalltracker/input_hashes.csv'
ENFORCED = ['rgb_sha256', 'gt_sha256', 'query_sha256']  # metadata.json embeds a machine path; recorded only
# vr_fair_prepare.extract reads the ZIP-part list from this fixed path.
INVENTORY = ROOT / 'results/public_gt_20261013/vr_archive_inventory.json'
TREE_API = f'https://huggingface.co/api/datasets/robotflow/vr-folding/tree/{REVISION}/data/folding'
PART = re.compile(r'folding_dataset\.(?:z\d+|zip)$')


def load_plan():
    assert sha(PLAN) == PLAN_SHA256, 'Frozen plan differs from the published COHORT.json; audit before use'
    return json.loads(PLAN.read_text())


def archive_inventory(plan):
    """List of {path,size} for the multi-part ZIP at the pinned revision, ordered as extract() expects."""
    if not INVENTORY.exists():
        import requests
        files, url = [], TREE_API
        while url:
            r = requests.get(url, timeout=120); r.raise_for_status()
            files += [dict(path=x['path'], size=x['size'], oid=x.get('oid'), lfs=x.get('lfs'))
                      for x in r.json() if x.get('type') == 'file' and PART.search(x['path'])]
            url = r.links.get('next', {}).get('url')
        write(INVENTORY, files)
    files = json.loads(INVENTORY.read_text())
    parts = [x for x in files if PART.search(x['path'])]
    disks = max(e['disk'] for a in plan['assets'] for e in a['entries'])
    # Disk n of a split ZIP is .z(n+1); the final disk is .zip. extract() verifies every member CRC.
    assert sum(x['path'].endswith('.zip') for x in parts) == 1 and len(parts) > disks, (len(parts), disks)
    assert {f'.z{i:02d}' for i in range(1, len(parts))} == {Path(x['path']).suffix for x in parts if not x['path'].endswith('.zip')}
    return parts


GT_COUNTS = ['position_count', 'moving_count', 'reappearance_events']


def published_references():
    """(group, condition) -> gt/query SHA256 and GT counts, identical across the six published models."""
    out = {}
    with PUBLISHED.open() as f:
        for row in csv.DictReader(f):
            key = (row['group'], row['condition'])
            value = dict(gt_sha256=row['gt_sha256'], query_sha256=row['query_sha256'],
                         **{k: int(row[k]) for k in GT_COUNTS})
            assert out.setdefault(key, value) == value, f'Inconsistent published references for {key}'
    return out


def reference_inputs():
    """clip id -> the reference rgb/gt/query/metadata SHA256 (INPUT_HASHES)."""
    with INPUT_HASHES.open() as f:
        return {row['clip']: row for row in csv.DictReader(f)}


def gt_counts(clip):
    """The model-independent counts that vr_fair_report.score_arrays reports for a clip."""
    import numpy as np
    from tracking_benchmark.campaigns.vr_fair_report import reappearance_windows
    gt = np.load(clip / 'gt.npz'); meta = json.loads((clip / 'metadata.json').read_text())
    q = np.array([[x['frame_id'], x['x'], x['y']] for x in json.loads((clip / 'queries.json').read_text())])
    ref = gt['tracks']; W, H = meta['working_wh']
    valid = (np.arange(len(ref))[:, None] > q[None, :, 0]) & gt['visible'] & gt['visibility_labeled'] & gt['position_labeled']
    initial = ref[q[:, 0].astype(int), np.arange(len(q))]
    moving = valid & (np.linalg.norm((ref - initial) * [256 / W, 256 / H], axis=-1) >= 16)
    inside = np.isfinite(ref).all(-1) & (ref[..., 0] >= 0) & (ref[..., 0] < W) & (ref[..., 1] >= 0) & (ref[..., 1] < H)
    return dict(position_count=int(valid.sum()), moving_count=int(moving.sum()),
                reappearance_events=len(reappearance_windows(gt['visible'], gt['visibility_labeled'], inside)))


def select(plan, groups=None, limit=None, split=None):
    assets = list(enumerate(plan['assets']))  # index = original queue number
    if groups:
        unknown = set(groups) - {a['group'] for _, a in assets}
        assert not unknown, f'Not in the frozen plan: {sorted(unknown)}'
        assets = [(i, a) for i, a in assets if a['group'] in groups]
    if split:
        assets = [(i, a) for i, a in assets if a['split'] == split]
    return assets[:limit] if limit else assets


def prepare(selected, data, workers, retry_failed):
    if retry_failed:
        for _, a in selected:
            done = data / 'quality' / f"{a['group']}.json"
            if done.exists() and json.loads(done.read_text())['status'] != 'reference_valid':
                kept = data / 'quality_failed' / f"{a['group']}_{int(time.time())}.json"
                kept.parent.mkdir(parents=True, exist_ok=True); shutil.move(done, kept)
    rows = {}
    todo = [a for _, a in selected if not (data / 'quality' / f"{a['group']}.json").exists()]
    # Phase 1, downloads only. extract() rewrites the shared zarr .zgroup files (truncate, then write)
    # after every asset, so a concurrent zarr.open in another process can read an empty file.
    # Downloading everything before any rendering starts keeps writers and readers apart.
    with ProcessPoolExecutor(max_workers=min(workers, 8)) as pool:
        futures = {pool.submit(extract, a, data / 'source'): a['group'] for a in todo}
        for n, future in enumerate(as_completed(futures), 1):
            group = futures[future]
            try:
                future.result(); print(f'[download {n}/{len(futures)}] {group}', flush=True)
            except Exception as e:  # not written to quality/: a rerun retries the download
                rows[group] = dict(group=group, status='download_failed', error=repr(e))
                print(f'[download {n}/{len(futures)}] {group} FAILED {e!r}', flush=True)
    # An interrupted run can leave a .zgroup truncated; restore the exact bytes extract() writes.
    for path in (data / 'source' / 'extracted').rglob('.zgroup'):
        if path.read_text() != '{"zarr_format":2}':
            path.write_text('{"zarr_format":2}'); print(f'restored {path.relative_to(data)}', flush=True)
    # Phase 2, rendering and references. Every source is on disk, so extract() returns at once.
    ready = [a for _, a in selected if a['group'] not in rows]
    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(prepare_one, a, str(data)): a['group'] for a in ready}
        for n, future in enumerate(as_completed(futures), 1):
            rows[futures[future]] = row = future.result()
            print(f'[prepare {n}/{len(futures)}] {row["group"]} {row["status"]} {row.get("preparation_seconds", 0):.0f}s'
                  + (f' {row["error"]}' if row['status'] != 'reference_valid' else ''), flush=True)
    return rows


def verify(selected, data, rows, published, reference):
    """Per clip: matches published and reference hashes, development (reference only), or mismatch/missing."""
    results = []
    for index, a in selected:
        row = rows.get(a['group']) or {}
        for condition in ['uniform', 'texture']:
            clip = data / 'prepared' / f"{condition}_{a['group']}"
            item = dict(index=index, group=a['group'], category=a['category'], split=a['split'],
                        condition=condition, path=str(clip.relative_to(ROOT)))
            if row.get('status') != 'reference_valid' or not (clip / 'metadata.json').exists():
                item.update(status='not_prepared', error=row.get('error')); results.append(item); continue
            gt, query = sha(clip / 'gt.npz'), sha(clip / 'queries.json')
            item.update(gt_sha256=gt, query_sha256=query, rgb_sha256=sha(clip / 'rgb.npy'), frames=row['frames'])
            ref = reference.get(clip.name)
            bad = [k for k in ENFORCED if ref is None or ref[k] != item[k]]
            expected = published.get((a['group'], condition))
            if bad:  # e.g. a re-render with other library versions: GT may match while the pixels do not
                item.update(status='input_mismatch', mismatched=bad, reference=ref)
            elif expected is None:
                item['status'] = 'unpublished_development' if a['split'] == 'development' else 'unpublished'
            else:
                counts = gt_counts(clip)
                item['gt_counts_match'] = all(counts[k] == expected[k] for k in GT_COUNTS)
                if (expected['gt_sha256'], expected['query_sha256']) == (gt, query):
                    item['status'] = 'matches_published'
                else:
                    item.update(status='hash_mismatch', gt_counts=counts, published=expected)
            results.append(item)
    return results


def enqueue(root, clips, models, allow_unverified):
    ok = {'matches_published', 'unpublished_development'} | (
        {'hash_mismatch', 'input_mismatch', 'unpublished'} if allow_unverified else set())
    queued = 0
    for c in clips:
        if c['status'] not in ok:
            continue
        clip = ROOT / c['path']; meta = json.loads((clip / 'metadata.json').read_text())
        job = dict(path=c['path'], clip=clip.name, source_group=c['group'], category=c['category'],
                   condition=meta['condition'], split=c['split'], frames=c['frames'],
                   query_sha256=c['query_sha256'], metadata_sha256=sha(clip / 'metadata.json'),
                   gt_sha256=c['gt_sha256'], rgb_sha256=c['rgb_sha256'], reference_check=c['status'])
        for model in models:
            path = root / 'queue' / model / f"{c['index']:03d}_{clip.name}.json"
            if path.exists():
                old = json.loads(path.read_text())
                assert old == job, f'{path} was queued with different inputs; use a new --root'
            else:
                write(path, job)
            queued += 1
    return queued


def main():
    known = MODELS + sorted(load_extra_models())
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root', type=Path, default=ROOT / 'results/vr_fair100_rebuild',
                   help='campaign folder: queue/, job_results/, runs/, logs/ (worker --root)')
    p.add_argument('--data', type=Path, default=ROOT / 'data/vr_fair_20261028',
                   help='source and prepared-clip cache (the protocol\'s original path)')
    p.add_argument('--models', nargs='+', default=None,
                   help=f'models to queue; default: every model in the DiTallTracker config. Known: {known}')
    p.add_argument('--groups', nargs='+', help='only these source groups')
    p.add_argument('--limit', type=int, help='only the first N assets of the frozen order (4 categories interleaved)')
    p.add_argument('--split', choices=['development', 'evaluation'])
    p.add_argument('--workers', type=int, default=4, help='CPU preparation processes')
    p.add_argument('--retry-failed', action='store_true', help='re-prepare assets whose cached preparation failed')
    p.add_argument('--enqueue-only', action='store_true', help='do not download or render; queue already-prepared clips')
    p.add_argument('--any-numpy', action='store_true', help='skip the numpy 1.26 check (hashes will not match)')
    p.add_argument('--allow-unverified', action='store_true',
                   help='also queue clips whose hashes differ from the published package (not comparable)')
    a = p.parse_args()
    root, data = a.root.resolve(), a.data.resolve()
    for path in (root, data):
        assert path.is_relative_to(ROOT), f'{path} must be inside the repository (provenance uses relative paths)'
    models = a.models if a.models is not None else sorted(load_extra_models())
    unknown = set(models) - set(known)
    assert not unknown, f'Unknown models {sorted(unknown)}; add them to the DiTallTracker config'

    import numpy
    if not a.enqueue_only and not a.any_numpy and not numpy.__version__.startswith('1.26.'):
        raise SystemExit(f'numpy {numpy.__version__}: install requirements-vr-prep.txt (numpy 1.26) so prepared '
                         'clips match the published hashes, or pass --any-numpy')
    plan = load_plan(); selected = select(plan, a.groups, a.limit, a.split)
    if not a.enqueue_only:
        archive_inventory(plan)  # network: only needed to download sources
    if a.enqueue_only:
        rows = {x['group']: json.loads((data / 'quality' / f"{x['group']}.json").read_text())
                for _, x in selected if (data / 'quality' / f"{x['group']}.json").exists()}
    else:
        rows = prepare(selected, data, a.workers, a.retry_failed)
    clips = verify(selected, data, rows, published_references(), reference_inputs())
    queued = enqueue(root, clips, models, a.allow_unverified) if models else 0
    if not (root / 'frozen_evaluation_plan.json').exists():
        root.mkdir(parents=True, exist_ok=True); shutil.copy(PLAN, root / 'frozen_evaluation_plan.json')

    counts = {}
    for c in clips:
        counts[c['status']] = counts.get(c['status'], 0) + 1
    status = dict(updated_unix=time.time(), plan_sha256=PLAN_SHA256, source_revision=REVISION,
                  selected_assets=len(selected), clip_status_counts=counts, models=models, queued_jobs=queued,
                  clips=clips)
    write(root / 'rebuild_status.json', status)
    if models:
        # Lets workers exit when the queue drains; a later rebuild run simply queues more and rewrites it.
        write(root / 'queue_closed.json', dict(status='queued by vr_fair_rebuild', assets=len(selected),
                                               queued_jobs=queued, created_unix=time.time()))
    print(json.dumps(dict(selected_assets=len(selected), clip_status_counts=counts, queued_jobs=queued,
                          status_file=str(root / 'rebuild_status.json')), indent=2))
    bad = [c for c in clips if c['status'] in ('hash_mismatch', 'input_mismatch', 'not_prepared', 'unpublished')]
    if bad:
        print(f'{len(bad)} clip(s) not verified; see rebuild_status.json. They were '
              + ('queued anyway (--allow-unverified).' if a.allow_unverified else 'not queued.'))
        raise SystemExit(1)


if __name__ == '__main__':
    main()
