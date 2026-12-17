"""Build a blinded event review pack and audit frozen six-clip tracking outputs.

Prepared frame IDs index arrays; source frame IDs are taken only from frame_mapping.
Candidate selection uses human v0 annotations, never tracker predictions.
"""
from tracking_benchmark import repository_relative_path
import argparse
import csv
import hashlib
import html
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
METHODS = ('vggt_tapip3d_continuous', 'cotracker3_online', 'bootstapir', 'alltracker')
SCHEMA = 'material-event-review-v1'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def read_json(path):
    return json.loads(Path(path).read_text())


def write_json(path, data):
    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n')


def pack_fingerprint(pack):
    return hashlib.sha256(json.dumps({k: v for k, v in pack.items() if k != 'pack_id'}, sort_keys=True).encode()).hexdigest()


def reference_rows(path):
    with Path(path).open() as handle:
        return list(csv.DictReader(handle))


def visible_row(row):
    return row['state'] == 'visible' and row['position_labeled'].lower() == 'true'


def transitions(rows):
    """Unknown annotations break adjacency; never bridge an ambiguous interval."""
    previous, events = {}, []
    for row in sorted(rows, key=lambda r: (int(r['frame_id']), r['point_id'])):
        pid = row['point_id']
        if row['state'] == 'ambiguous' or row['visibility_labeled'].lower() != 'true':
            previous.pop(pid, None)
            continue
        prev = previous.get(pid)
        if visible_row(row) and prev and prev['state'] in ('occluded', 'out_of_frame'):
            events.append(dict(point_id=pid, anchor=int(row['frame_id']),
                               previous_hidden=int(prev['frame_id']), kind='reappearance_candidate'))
        previous[pid] = row
    return events


def select_candidates(rows, queries, total_frames):
    candidates = transitions(rows)
    # Earliest/latest distinct transitions. Prefer a full 16-frame follow-up.
    full = [e for e in candidates if e['anchor'] + 16 < total_frames]
    pool = full if len(full) >= 2 else candidates
    chosen = [pool[0]] if pool else []
    if len(pool) > 1:
        chosen.append(pool[-1])
    # GT-only movement/stability proxies, not asserted motion-onset times.
    qmap = {q['point_id']: q for q in queries}
    movement = []
    previous = {}
    for row in sorted(rows, key=lambda r: (int(r['frame_id']), r['point_id'])):
        pid, t = row['point_id'], int(row['frame_id'])
        if not visible_row(row):
            previous.pop(pid, None)
            continue
        xy = np.array([float(row['x']), float(row['y'])])
        q = qmap[pid]
        if t > q['frame_id'] and t + 16 < total_frames:
            displacement = float(np.linalg.norm(xy - [q['x'], q['y']]))
            prev = previous.get(pid)
            speed = float(np.linalg.norm(xy - prev[1]) / (t - prev[0])) if prev else None
            movement.append((displacement, speed, pid, t))
        previous[pid] = (t, xy)
    for kind in ('motion_control_candidate', 'stable_control_candidate'):
        if len(chosen) == 2:
            break
        used = {(e['point_id'], e['anchor']) for e in chosen}
        eligible = [x for x in movement if (x[2], x[3]) not in used]
        if kind.startswith('stable'):
            eligible = [x for x in eligible if x[1] is not None]
            item = min(eligible, key=lambda x: (x[1], x[3], x[2]))
        else:
            item = max(eligible, key=lambda x: (x[0], -x[3], x[2]))
        chosen.append(dict(point_id=item[2], anchor=item[3], previous_hidden=None, kind=kind))
    if len(chosen) != 2:
        raise ValueError('Need two reviewable candidates per clip')
    return chosen


def position_metrics(tracks, predicted_visible, labels, wh):
    """Common visible-GT denominator; hidden predictions count, missing fail."""
    errors, visibility = [], []
    for row in labels:
        state, t = row['state'], int(row['frame_id'])
        if state == 'ambiguous':
            continue
        visibility.append((state == 'visible', bool(predicted_visible[t])))
        if state == 'visible':
            xy = np.array([float(row['x']), float(row['y'])])
            error = np.linalg.norm((tracks[t] - xy) * (256 / np.asarray(wh)))
            errors.append(float(error) if np.isfinite(error) else float('inf'))
    e = np.array(errors)
    finite = e[np.isfinite(e)]
    visible_gt = sum(a for a, _ in visibility)
    hidden_gt = len(visibility) - visible_gt
    return dict(position_count=len(e), finite_count=len(finite),
                finite_epe_256=float(finite.mean()) if len(finite) else None,
                missing_rate=float((~np.isfinite(e)).mean()) if len(e) else None,
                pck={str(t): float((e < t).mean()) if len(e) else None for t in (1, 2, 4, 8, 16)},
                delta_avg=float(np.mean([(e < t).mean() for t in (1, 2, 4, 8, 16)])) if len(e) else None,
                visibility_count=len(visibility), visible_gt=visible_gt, hidden_gt=hidden_gt,
                false_hidden_count=sum(a and not b for a, b in visibility),
                false_visible_count=sum(not a and b for a, b in visibility))


def audit_run(run, spec, metadata, queries, rows):
    folder = ROOT / run['path']
    meta = read_json(folder / 'run.json')
    with np.load(folder / 'predictions.npz') as p:
        ids = list(map(str, p['point_ids']))
        expected = {q['point_id']: q for q in queries}
        assert len(ids) == len(set(ids)) and set(ids) == set(expected), 'Point ID mismatch'
        q = np.array([[expected[i]['frame_id'], expected[i]['x'], expected[i]['y']] for i in ids])
        assert np.allclose(p['queries'], q, atol=1e-4, rtol=0), 'Query mismatch'
        n, start = metadata['frames'], int(q[0, 0])
        assert p['tracks'].shape == (n, len(ids), 2), 'Timeline shape mismatch'
        assert p['visible'].shape == p['visibility_score'].shape == (n, len(ids))
        assert meta['input_metadata']['source_sha256'] == metadata['source_sha256']
        assert meta['input_metadata']['protocol_id'] == metadata['protocol_id']
        assert meta['query_sha256'] == sha(ROOT / spec['queries'])
        assert list(meta['input_wh']) == list(metadata['working_wh'])
        if start:
            assert np.isnan(p['tracks'][:start]).all() and not p['visible'][:start].any()
        score = p['visibility_score'][start:]
        assert np.isfinite(score).all() and ((score >= 0) & (score <= 1)).all()
        points = []
        for j, pid in enumerate(ids):
            tracks = p['tracks'][:, j]
            d = np.linalg.norm(np.diff(tracks[start:], axis=0), axis=1)
            finite = d[np.isfinite(d)]
            labels = [r for r in rows if r['point_id'] == pid and int(r['frame_id']) > start
                      and r['visibility_labeled'].lower() == 'true']
            init_error = np.linalg.norm(tracks[start] - q[j, 1:])
            points.append(dict(point_id=pid, query_error_pixels=float(init_error) if np.isfinite(init_error) else None,
                               finite_steps=len(finite), nearly_stationary_steps=int((finite <= 0.05).sum()),
                               stationarity_threshold_working_pixels=0.05,
                               metrics=position_metrics(tracks, p['visible'][:, j], labels, metadata['working_wh'])))
        return dict(status='passed', path=str(repository_relative_path(folder, ROOT)), points=points,
                    predictions_sha256=sha(folder / 'predictions.npz'), run_sha256=sha(folder / 'run.json'),
                    temporal_protocol=meta.get('temporal_protocol'),
                    chunk_boundaries=meta.get('chunk_boundaries'),
                    update_boundary_evidence='metadata only; actual per-update tensors were not saved',
                    warning='Small coordinate steps do not identify background attachment or its cause.')


def build(manifest_path, output):
    import cv2
    if output.exists():
        raise ValueError('Use a new output directory; review work must not be overwritten')
    manifest = read_json(manifest_path)
    output.mkdir(parents=True)
    events, audits = [], []
    for clip, spec in manifest['clips'].items():
        prepared = ROOT / spec['prepared']
        metadata = read_json(prepared / 'metadata.json')
        queries = read_json(ROOT / spec['queries'])
        rows = reference_rows(ROOT / spec['reference'])
        mapping = reference_rows(prepared / 'frame_mapping.csv')
        rgb = np.load(prepared / 'rgb.npy', mmap_mode='r')
        assert len(rgb) == len(mapping) == metadata['frames']
        assert rgb.shape[1:3] == tuple(metadata['working_wh'][::-1])
        assert [int(r['frame_id']) for r in mapping] == list(range(len(rgb)))
        assert sha(ROOT / metadata['source_path']) == metadata['source_sha256']
        qmap = {q['point_id']: q for q in queries}
        for row in rows:
            t = int(row['frame_id'])
            assert int(row['source_frame_id']) == int(mapping[t]['source_frame_id'])
            assert abs(float(row['source_time_sec']) - float(mapping[t]['source_time_sec'])) < 1e-6
        for i, candidate in enumerate(select_candidates(rows, queries, len(rgb)), 1):
            eid = f'{clip}_e{i}'
            folder = output / eid
            folder.mkdir()
            q = qmap[candidate['point_id']]
            a = candidate['anchor']
            lo, hi = max(q['frame_id'], a - 24), min(len(rgb) - 1, a + 40)
            frames = sorted(set(range(lo, hi + 1)) | {q['frame_id']})
            for t in frames:
                assert cv2.imwrite(str(folder / f'{t:06d}.jpg'), cv2.cvtColor(rgb[t], cv2.COLOR_RGB2BGR))
            events.append(dict(event_id=eid, clip=clip, **candidate, query=q,
                               start=lo, end=hi, total_frames=len(rgb), working_wh=metadata['working_wh'],
                               anchor_min=max(lo, a - 8), anchor_max=min(hi - 1, a + 8),
                               source_frames={str(t): int(mapping[t]['source_frame_id']) for t in frames},
                               reference_sha256=sha(ROOT / spec['reference']), query_sha256=sha(ROOT / spec['queries']),
                               source_sha256=metadata['source_sha256'], metadata_sha256=sha(prepared / 'metadata.json'),
                               frame_mapping_sha256=sha(prepared / 'frame_mapping.csv'),
                               review_status='pending', prepared=spec['prepared']))
        for method in manifest['methods']:
            if method['id'] in METHODS:
                try:
                    audit = audit_run(method['runs'][clip], spec, metadata, queries, rows)
                except (AssertionError, KeyError, ValueError, FileNotFoundError) as exc:
                    audit = dict(status='failed', error=str(exc))
                audits.append(dict(clip=clip, method=method['id'], **audit))
    pack = dict(schema=SCHEMA, manifest=str(repository_relative_path(manifest_path.resolve(), ROOT)),
                manifest_sha256=sha(manifest_path), selection='v0-only chronological first/last transitions; GT-motion controls',
                scope='Development candidates; not confirmed reappearance times or material identities.', events=events)
    pack['pack_id'] = pack_fingerprint(pack)
    write_json(output / 'events.json', pack)
    audit_report = dict(scope='Structural checks and sparse v0 diagnostics; no visual identity adjudication.', runs=audits)
    write_json(output / 'engineering_audit.json', audit_report)
    template = (ROOT / 'tracking_benchmark/templates/event_review.html').read_text()
    (output / 'review.html').write_text(template.replace('__PACK__', json.dumps(pack, ensure_ascii=False).replace('<', '\\u003c')))
    cards = ['# Event evidence cards', '', 'Candidate anchors use sparse v0, not confirmed event timing. Review images without model predictions first.', '']
    for e in events:
        cards += [f"## {e['event_id']}", '',
                  f"{e['kind']}; point {e['point_id']}; prepared anchor {e['anchor']}; source frame {e['source_frames'][str(e['anchor'])]}; pending human review.", '',
                  f"![Candidate RGB]({e['event_id']}/{e['anchor']:06d}.jpg)", '']
    (output / 'CARDS.md').write_text('\n'.join(cards))
    print(json.dumps(dict(events=len(events), audit_pass=sum(r['status'] == 'passed' for r in audits),
                          audit_fail=sum(r['status'] != 'passed' for r in audits), output=str(output))))


def validate_review(pack, review):
    """Fail closed on stale packs, missing labels or unconfirmed identities."""
    if pack_fingerprint(pack) != pack.get('pack_id'):
        raise ValueError('Candidate pack content changed; regenerate/version the review pack')
    if (review.get('schema') != SCHEMA or review.get('manifest_sha256') != pack['manifest_sha256']
            or review.get('pack_id') != pack['pack_id']):
        raise ValueError('Review schema/manifest mismatch')
    if not str(review.get('reviewer', '')).strip():
        raise ValueError('Reviewer identity required')
    expected = {e['event_id']: e for e in pack['events']}
    seen, accepted = set(), []
    for item in review.get('events', []):
        eid = item['event_id']
        if eid not in expected or eid in seen:
            raise ValueError('Unknown/duplicate event')
        seen.add(eid)
        e = expected[eid]
        if item.get('confirmed') is not True:
            continue
        if item.get('identity_definition') not in ('surface_side', 'through_thickness', 'semantic_landmark'):
            raise ValueError(f'{eid}: identity definition required')
        a = item['anchor']
        if not isinstance(a, int) or isinstance(a, bool) or not e['anchor_min'] <= a <= e['anchor_max']:
            raise ValueError(f'{eid}: anchor outside reviewed window')
        rows = item['labels']
        ts = [r['frame_id'] for r in rows]
        end = min(e['total_frames'] - 1, a + 16)
        if ts != list(range(a, end + 1)):
            raise ValueError(f'{eid}: need consecutive labels including anchor and up to 16 following frames')
        for row in rows:
            if row.get('source_frame_id') != e['source_frames'][str(row['frame_id'])]:
                raise ValueError(f'{eid}: wrong source mapping')
            if row['state'] not in ('visible', 'occluded', 'out_of_frame', 'ambiguous'):
                raise ValueError(f'{eid}: unreviewed or invalid state')
            if row['state'] == 'visible':
                xy = [row.get('x'), row.get('y')]
                if any(not isinstance(v, (int, float)) or isinstance(v, bool) for v in xy):
                    raise ValueError(f'{eid}: visible coordinates required')
                if not np.isfinite(xy).all() or not (0 <= xy[0] < e['working_wh'][0] and 0 <= xy[1] < e['working_wh'][1]):
                    raise ValueError(f'{eid}: invalid visible coordinates')
            elif row.get('x') is not None or row.get('y') is not None:
                raise ValueError(f'{eid}: hidden/ambiguous rows must not contain positions')
        if rows[0]['state'] != 'visible':
            raise ValueError(f'{eid}: anchor must be visibly identifiable')
        if e['kind'] == 'reappearance_candidate' and item.get('first_reappearance_confirmed') is not True:
            raise ValueError(f'{eid}: exact first reappearance has not been confirmed')
        accepted.append(dict(**e, adjudication=item, reviewer=review['reviewer']))
    return accepted


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    b = sub.add_parser('build')
    b.add_argument('--manifest', type=Path, default=ROOT / 'results/tracker_comparison_jobs.json')
    b.add_argument('--output', type=Path, required=True)
    v = sub.add_parser('validate-review')
    v.add_argument('--pack', type=Path, required=True)
    v.add_argument('--review', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'build':
        build(args.manifest, args.output)
    else:
        accepted = validate_review(read_json(args.pack), read_json(args.review))
        print(json.dumps(dict(confirmed_events=len(accepted), oracle_eligible=sum(e['kind'] == 'reappearance_candidate' and e['adjudication']['identity_definition'] != 'semantic_landmark' for e in accepted))))


if __name__ == '__main__':
    main()
