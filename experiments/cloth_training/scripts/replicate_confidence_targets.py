"""Replay the preselected 2×2 WAN confidence comparison on the fixed reserve assets."""
import csv
import json
from pathlib import Path

import numpy as np
import torch
from replicate_visibility import AUDIT, RESULT, read, sha
from vr_adaptation import make_model, model_state
from tracking_benchmark.evaluation.vr_official_metrics import score
from vr_wan_alltracker import inputs, predict
from vr_visibility_hysteresis import visibility


def main():
    plan = RESULT/'frozen_plan.json'
    design = read(plan)
    assert sha(plan) == '561ed6e0a57cea2a61876669ce1bdf08793be777ff77720a6dc7df3bea498c60'
    target_dir = RESULT/'confidence'
    target_dir.mkdir(exist_ok=True)
    for arm in ('wan_hard4','wan_five_radii'):
        weights = RESULT.parent/arm/'latest.pt'
        digest = sha(weights)
        tracker, optimizer, _ = make_model(arm, False)
        del optimizer
        state = torch.load(weights,weights_only=True,map_location='cpu')
        assert state['design']['arm'] == arm and len(state['history']) == 496
        assert model_state(tracker,arm).keys() == state['model'].keys()
        tracker.load_state_dict(state['model'],strict=False)
        del state
        tracker.eval()
        rows = []
        for item in design['items']:
            video, q, ids = inputs(item)
            pred = predict(tracker,video,q)
            gt_file = AUDIT/item['path']/'gt.npz'
            assert sha(gt_file) == item['gt_sha256']
            with np.load(gt_file) as gt:
                np.testing.assert_array_equal(ids,gt['point_ids'])
                def aj(mask):
                    return 100*score(gt,dict(tracks=pred['tracks'],visible=mask),q,(256,256))['average_jaccard']
                static = aj(pred['visible'])
                temporal = aj(visibility(pred['visibility_score'],*design['temporal']))
            rows.append(dict(clip=item['clip'],category=item['category'],source_group=item['source_group'],
                             condition=item['condition'],AJ=temporal,diff_AJ=temporal-static,checkpoint_sha256=digest))
        assert len(rows) == 48
        path = target_dir/(arm+'.csv')
        temporary = path.with_suffix('.tmp')
        with temporary.open('w') as handle:
            writer=csv.DictWriter(handle,fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)
        temporary.replace(path)
        print(arm, len(rows), digest, flush=True)
        del tracker
        torch.cuda.empty_cache()


if __name__=='__main__':
    torch.set_num_threads(2)
    main()
