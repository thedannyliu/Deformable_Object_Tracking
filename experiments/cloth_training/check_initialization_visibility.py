"""Measure reported visibility at labeled times for each fresh-head checkpoint."""
import csv
import json
from pathlib import Path

import numpy as np


def measure(adapt, workspace, output):
    queue = workspace/'results/vr_fair100_20261028/queue/alltracker'
    items = [json.loads(p.read_text()) for p in sorted(queue.glob('*.json'))]
    items = [r for r in items if r['split']=='evaluation']
    assert len(items)==192 and len({r['source_group'] for r in items})==96
    rows = []
    for stage in ('before','after'):
        folder=adapt/'dit_fresh'/stage
        if not (folder/'summary.json').exists():
            return {}
        for item in items:
            with np.load(folder/(item['clip']+'.npz')) as pred, np.load(workspace/item['path']/'gt.npz') as gt:
                np.testing.assert_array_equal(pred['point_ids'],gt['point_ids'])
                mask=gt['visibility_labeled'] & (np.arange(len(gt['visible']))[:,None] > pred['queries'][None,:,0])
                visible=pred['visible'][mask]
                assert visible.size and np.isfinite(pred['visibility_score']).all()
                rows.append(dict(clip=item['clip'],stage=stage,condition=item['condition'],
                                 garment=item['source_group'],reported_visible=int(visible.sum()),labeled_samples=int(visible.size)))
    output.parent.mkdir(exist_ok=True)
    with output.open('w') as handle:
        writer=csv.DictWriter(handle,fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    return {stage:100*np.mean([r['reported_visible']/r['labeled_samples'] for r in rows if r['stage']==stage])
            for stage in ('before','after')}
