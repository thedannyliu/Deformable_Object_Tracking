"""Score frozen VR-v1 predictions against corrected prefix reference; no inference."""
import argparse
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT, read_json, write_json, sha
from metrics import evaluate
from evaluate_public_gt import bootstrap


def compare(campaign_path, corrected_plan, output):
    campaign = read_json(campaign_path)
    old_specs = {Path(s['path']).name: s for s in read_json(campaign['plan'])['clips']}
    corrected = {s['source_group']: ROOT/s['path'] for s in read_json(corrected_plan)['clips']}
    rows = []
    for job in campaign['jobs']:
        if job['status'] not in ('completed', 'cached'):
            continue
        spec = old_specs[job['clip']]
        if spec['dataset'] != 'VR-Folding-rendered':
            continue
        old_clip = ROOT/spec['path']; new_clip = corrected[spec['source_group']]
        old = np.load(old_clip/'gt.npz'); new = np.load(new_clip/'gt.npz')
        folder = ROOT/job.get('output', str(Path(campaign_path).parent/job['clip']/job['model']))
        pred = np.load(folder/'predictions.npz'); length = len(pred['tracks'])
        assert list(old['point_ids']) == list(new['point_ids']) == list(pred['point_ids'])
        np.testing.assert_allclose(old['tracks'], new['tracks'][:length], atol=1e-5, rtol=0)
        om = read_json(old_clip/'metadata.json'); nm = read_json(new_clip/'metadata.json')
        assert om['source_frame_ids'] == nm['source_frame_ids'][:length]
        np.testing.assert_array_equal(np.load(old_clip/'rgb.npy', mmap_mode='r'),
                                      np.load(new_clip/'rgb.npy', mmap_mode='r')[:length])
        qs = read_json(new_clip/'queries.json')
        np.testing.assert_allclose(pred['queries'], [[q['frame_id'], q['x'], q['y']] for q in qs], atol=1e-5, rtol=0)
        conditions = {}
        for label, gt in [('pixel_proxy_v1', old), ('material_ray_v2_prefix', new)]:
            conditions[label] = evaluate(gt['tracks'][:length], gt['visible'][:length],
                pred['tracks'], pred['visible'], pred['queries'][:, 0], *om['working_wh'],
                gt['position_labeled'][:length], gt['visibility_labeled'][:length])
        rows.append(dict(source_group=spec['source_group'], split=spec['split'], model=job['model'],
            frames=length, predictions_sha256=sha(folder/'predictions.npz'),
            old_gt_sha256=sha(old_clip/'gt.npz'), corrected_gt_sha256=sha(new_clip/'gt.npz'),
            visibility_known_disagreement=int(((old['visible'] != new['visible'][:length]) &
                old['visibility_labeled'] & new['visibility_labeled'][:length]).sum()),
            newly_known_samples=int((~old['visibility_labeled'] & new['visibility_labeled'][:length]).sum()),
            conditions=conditions))
    summary = []
    for model in sorted({r['model'] for r in rows}):
        selected = [r for r in rows if r['model'] == model and r['split'] == 'heldout']
        values = [r['conditions']['material_ray_v2_prefix']['pck']['4'] -
                  r['conditions']['pixel_proxy_v1']['pck']['4'] for r in selected]
        summary.append(dict(model=model, corrected_minus_old_pck4=bootstrap(values)))
    output.mkdir(parents=True, exist_ok=True)
    write_json(output/'reference_sensitivity.json', dict(
        scope='Identical frozen predictions, RGB prefixes, material IDs and queries. Only visibility reference changes; score differences are not model improvements. Full-v2 inference is a separate temporal coverage expansion, not new independent assets.',
        rows=rows, summary=summary, scorer_sha256=sha(__file__)))
    print('REFERENCE SENSITIVITY', len(rows), flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    for key in ['campaign', 'corrected-plan', 'output']:
        p.add_argument('--'+key, type=Path, required=True)
    a = p.parse_args(); compare(a.campaign, a.corrected_plan, a.output)
