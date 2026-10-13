"""Separate dense reviewed follow-up from exploratory, unadjudicated v0 tail.

No interpolation across sparse labels. Motion strata use distance from the fixed
human anchor, not predictions. Anchor-hold is a deliberately stationary control.
"""
import argparse
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT, read_json, write_json, reference_rows, position_metrics, sha
from run_event_oracle import score, eligible_events


def motion_summary(labels, anchor, wh, times):
    visible = [r for r in labels if r['state'] == 'visible']
    xy = np.array([[r['x'], r['y']] for r in visible], dtype=float)
    scale = 256 / np.array(wh)
    distances = np.linalg.norm((xy - [anchor['x'], anchor['y']]) * scale, axis=1)
    return dict(visible_samples=len(visible),
                max_anchor_displacement_256=float(distances.max()) if len(distances) else None,
                duration_seconds=times[int(labels[-1]['frame_id'])] - times[int(anchor['frame_id'])],
                note='Displacement from anchor is not speed, path length, deformation, or object-normalized motion.')


def score_horizon(campaign_path):
    c = read_json(campaign_path)
    if c.get('horizon') != 'clip_end':
        raise ValueError('Requires clip_end campaign')
    score(campaign_path)  # Recheck all review/source/baseline/model provenance.
    pack, review = read_json(c['pack_path']), read_json(c['review_path'])
    events = {e['event_id']: e for e in eligible_events(pack, review)}
    manifest = read_json(ROOT / pack['manifest'])
    records = []
    for job in c['jobs']:
        e = events[job['event_id']]
        anchor = e['adjudication']['labels'][0]
        a = anchor['frame_id']
        dense = job['labels']
        v0 = reference_rows(ROOT / manifest['clips'][e['clip']]['reference'])
        tail = []
        for r in v0:
            if r['point_id'] != job['point_id'] or int(r['frame_id']) <= dense[-1]['frame_id']:
                continue
            # Retain ambiguity explicitly; do not infer invisible labels or positions.
            state = r['state']
            if r['visibility_labeled'].lower() != 'true' or (state == 'visible' and r['position_labeled'].lower() != 'true'):
                state = 'ambiguous'
            tail.append(dict(frame_id=int(r['frame_id']), source_frame_id=int(r['source_frame_id']),
                             state=state, x=float(r['x']) if state == 'visible' else None,
                             y=float(r['y']) if state == 'visible' else None))
        mapping = reference_rows(ROOT / e['prepared'] / 'frame_mapping.csv')
        times = {int(r['frame_id']): float(r['source_time_sec']) for r in mapping}
        conditions = {}
        for name, folder in [('baseline', ROOT / job['baseline']), ('oracle_clip_end', Path(job['output']))]:
            with np.load(folder / 'predictions.npz') as p:
                j = list(map(str, p['point_ids'])).index(job['point_id'])
                if len(p['tracks']) != e['total_frames']:
                    raise ValueError('Inference does not reach clip end')
                conditions[name] = (p['tracks'][:, j], p['visible'][:, j])
        conditions['anchor_hold'] = (np.tile([anchor['x'], anchor['y']], (e['total_frames'], 1)),
                                     np.ones(e['total_frames'], dtype=bool))
        sets = {'reviewed_first16': dense, 'v0_later_all': tail}
        for lo, hi, name in [(0, 4, 'near_anchor_lt4'), (4, 16, 'displaced_4_to16'), (16, float('inf'), 'displaced_ge16')]:
            sets['v0_later_' + name] = [r for r in tail if r['state'] == 'visible'
                and lo <= np.linalg.norm((np.array([r['x'], r['y']]) - [anchor['x'], anchor['y']]) * 256 / np.array(e['working_wh'])) < hi]
        for name, rows in sets.items():
            records.append(dict(event_id=job['event_id'], model=job['model'], segment=name,
                evidence='human-reviewed dense' if name == 'reviewed_first16' else 'original v0 sparse; identity/sidedness not re-adjudicated',
                annotated_frames=[r['frame_id'] for r in rows], ambiguous_count=sum(r['state'] == 'ambiguous' for r in rows),
                motion=motion_summary(rows, anchor, e['working_wh'], times) if rows else None,
                conditions={k: position_metrics(xy, vis, rows, e['working_wh']) for k, (xy, vis) in conditions.items()}))
    result = dict(campaign_sha256=sha(campaign_path), review_sha256=c['review_sha256'],
                  scope='Full remaining clip after one privileged requery; v0 tail is exploratory, not new identity-certified GT.',
                  limitations=['Sparse labels cannot establish exact failure/recovery time.',
                               'No position interpolation over occlusion or ambiguous labels.',
                               'Motion bins are exploratory anchor displacements, not instantaneous speed or deformation.',
                               'History and joint query count still differ; baseline uses original queries.',
                               'Anchor hold predicts visible everywhere; its hidden-GT errors must be retained.'], results=records)
    write_json(campaign_path.parent / 'horizon_comparison.json', result)
    lines = ['# Full remaining-clip diagnostic', '', result['scope'], '',
             '| Event | Model | Segment | Visible GT | Baseline PCK4 | Oracle PCK4 | Hold PCK4 | Oracle false-hidden |',
             '|---|---|---|---:|---:|---:|---:|---:|']
    for r in records:
        if r['segment'] not in ('reviewed_first16', 'v0_later_all', 'v0_later_displaced_ge16'):
            continue
        b,o,h = [r['conditions'][k] for k in ('baseline','oracle_clip_end','anchor_hold')]
        def pct(v): return f'{v:.1%}' if v is not None else 'n/a'
        lines.append(f"| {r['event_id']} | {r['model']} | {r['segment']} | {o['position_count']} | {pct(b['pck']['4'])} | {pct(o['pck']['4'])} | {pct(h['pck']['4'])} | {o['false_hidden_count']} |")
    lines += ['', *['- '+v for v in result['limitations']], '']
    (campaign_path.parent / 'HORIZON_REPORT.md').write_text('\n'.join(lines))
    print('\n'.join(lines))
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign', required=True, type=Path)
    score_horizon(parser.parse_args().campaign)
