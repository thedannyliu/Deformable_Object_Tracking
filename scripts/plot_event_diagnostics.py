"""Render post-blind RGB/coordinate/visibility evidence; no automatic cause labels."""
import argparse
import csv
import html
from pathlib import Path

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

from event_diagnostics import ROOT, METHODS, read_json, write_json, reference_rows, position_metrics


def generate(pack_path):
    pack = read_json(pack_path)
    manifest = read_json(ROOT / pack['manifest'])
    dest = pack_path.parent
    report = []
    index = ['<!doctype html><meta charset="utf-8"><title>Post-blind event diagnostics</title>',
             '<h1>Post-blind diagnostics</h1><p>Inspect after the prediction-blind review. ',
             'Sparse v0 labels do not establish exact event timing, background attachment or recovery identity.</p>']
    for e in pack['events']:
        spec = manifest['clips'][e['clip']]
        rgb = np.load(ROOT / e['prepared'] / 'rgb.npy', mmap_mode='r')
        reference = [r for r in reference_rows(ROOT / spec['reference']) if r['point_id'] == e['point_id']
                     and r['visibility_labeled'].lower() == 'true' and e['start'] <= int(r['frame_id']) <= e['end']]
        fig, axes = plt.subplots(4, 3, figsize=(16, 13))
        details = []
        for row, method in enumerate(METHODS):
            run = ROOT / next(m for m in manifest['methods'] if m['id'] == method)['runs'][e['clip']]['path']
            meta = read_json(run / 'run.json')
            with np.load(run / 'predictions.npz') as p:
                j = list(map(str, p['point_ids'])).index(e['point_id'])
                tracks, visible, scores = p['tracks'][:, j], p['visible'][:, j], p['visibility_score'][:, j]
                ts = np.arange(e['start'], e['end'] + 1)
                a = e['anchor']
                axes[row, 0].imshow(rgb[a])
                # Hidden coordinates are deliberately drawn too; they are predictions, not GT.
                if np.isfinite(tracks[a]).all():
                    axes[row, 0].scatter(*tracks[a], c='magenta', marker='+' if visible[a] else 'x', s=100)
                gt = next((r for r in reference if int(r['frame_id']) == a and r['state'] == 'visible'), None)
                if gt:
                    axes[row, 0].scatter(float(gt['x']), float(gt['y']), edgecolors='lime', facecolors='none', s=120)
                axes[row, 0].set_xlim(-.5, e['working_wh'][0] - .5)
                axes[row, 0].set_ylim(e['working_wh'][1] - .5, -.5)
                axes[row, 0].set_title(method + '\nanchor: green v0 / pink prediction')
                axes[row, 0].axis('off')
                axes[row, 1].plot(ts, tracks[ts, 0], label='x (including hidden)')
                axes[row, 1].plot(ts, tracks[ts, 1], label='y (including hidden)')
                for k, color in [('x', 'C0'), ('y', 'C1')]:
                    rr = [r for r in reference if r['state'] == 'visible']
                    axes[row, 1].scatter([int(r['frame_id']) for r in rr], [float(r[k]) for r in rr], color=color, marker='x')
                axes[row, 2].plot(ts, scores[ts], label='visibility score')
                axes[row, 2].axhline(meta.get('visibility_threshold', .9), color='red', linestyle='--', label='native threshold')
                axes[row, 2].scatter([int(r['frame_id']) for r in reference], [r['state'] == 'visible' for r in reference], color='green', label='sparse v0 visibility')
                boundaries = [x['start'] for x in meta.get('chunk_boundaries', [])[1:]]
                for ax in axes[row, 1:]:
                    ax.axvline(a, color='black', linestyle=':', label='candidate anchor')
                    for boundary in boundaries:
                        if e['start'] <= boundary <= e['end']:
                            ax.axvline(boundary, color='gray', linestyle=':')
                    ax.set_xlabel('prepared frame (source map in CSV)')
                    ax.legend(fontsize=7)
                axes[row, 1].set_ylabel('working-image pixels')
                axes[row, 2].set_ylim(-.05, 1.05)
                with (dest / e['event_id'] / f'{method}_timeline.csv').open('w') as handle:
                    writer = csv.writer(handle)
                    writer.writerow(['frame_id', 'source_frame_id', 'x', 'y', 'pred_visible', 'visibility_score'])
                    for t in ts:
                        writer.writerow([t, e['source_frames'][str(t)], *tracks[t], bool(visible[t]), scores[t]])
                post = [r for r in reference if a < int(r['frame_id']) <= min(a + 16, e['total_frames'] - 1)]
                details.append(dict(method=method, sparse_post_candidate=position_metrics(tracks, visible, post, e['working_wh']),
                                    actual_update_tensors_available=False))
        fig.suptitle(e['event_id'] + ' | candidate timing; not adjudicated | no inferred identity switches')
        fig.tight_layout()
        fig.savefig(dest / e['event_id'] / 'diagnostics.png', dpi=110)
        plt.close(fig)
        report.append(dict(event_id=e['event_id'], clip=e['clip'], kind=e['kind'], methods=details))
        index.append(f'<h2>{html.escape(e["event_id"])}</h2><img style="max-width:100%" src="{e["event_id"]}/diagnostics.png">')
    (dest / 'diagnostics.html').write_text('\n'.join(index))
    assessment_path = dest / 'post_blind_assessments.csv'
    if not assessment_path.exists():
        with assessment_path.open('x') as handle:
            writer = csv.writer(handle)
            writer.writerow(['event_id', 'model', 'reviewer', 'prediction_target',
                             'identity_switch_confirmed', 'frame_id', 'source_frame_id', 'evidence_notes'])
            for e in pack['events']:
                for method in METHODS:
                    writer.writerow([e['event_id'], method, '', '', '', '', '', ''])
    write_json(dest / 'event_baseline_summary.json', dict(scope='Sparse v0 after unadjudicated candidate anchors; not dense event evaluation.', events=report))
    print(dest / 'diagnostics.html')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--pack', type=Path, required=True)
    generate(parser.parse_args().pack)
