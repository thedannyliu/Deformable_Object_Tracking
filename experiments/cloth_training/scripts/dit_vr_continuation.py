"""Compare continued VR training from the two completed one-pass DiTracker arms."""
import argparse
import fcntl
import json
import math
import os
from pathlib import Path
import time

import numpy as np
import torch

from vr_adaptation import (DST, END, QUEUE, SHARED, VR, EvaluationPredictor, digest, dit_loss,
                           AUDIT, inputs, make_model, model_state, objective, predict, run, sample_vr, save, score)
from cog_alltracker import CogVideoAllTracker

RESULTS = SHARED / 'results/dit_vr_eight_pass'
MILESTONES = (END, 2 * END, 4 * END, 8 * END)
PEAK_LR = 5e-5


def write_json(path, value):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(value, indent=2, allow_nan=False))
    tmp.replace(path)


def score_split(model, items, out, checkpoint):
    out.mkdir(parents=True, exist_ok=True)
    sha = digest(checkpoint)
    marker = out / 'checkpoint.json'
    if marker.exists():
        assert json.loads(marker.read_text()) == sha
    else:
        write_json(marker, sha)
    model.eval()
    dense=isinstance(model,CogVideoAllTracker)
    if not dense:
        predictor = EvaluationPredictor(model, interp_shape=(480,720), grid_size=5,
                                        single_point=False, n_iters=6).cuda().eval()
    values = {}
    for item in items:
        path = out / (item['clip'] + '.json')
        if not path.exists():
            if dense:
                video,queries,ids=inputs(item)
                torch.manual_seed(0)
                pred=predict(model,video,queries)
                gt_path=AUDIT/item['path']/'gt.npz'
                assert digest(gt_path)==item['gt_sha256']
                with np.load(gt_path) as gt:
                    np.testing.assert_array_equal(gt['point_ids'],ids)
                    metrics=score(gt,pred,queries,(256,256))
                with path.with_suffix('.npz.tmp').open('wb') as handle:
                    np.savez_compressed(handle,**pred,queries=queries,point_ids=ids,checkpoint_sha256=sha)
                path.with_suffix('.npz.tmp').replace(path.with_suffix('.npz'))
                write_json(path,dict(**item,metrics=metrics))
            else:
                run(item, predictor, out)
        row = json.loads(path.read_text())
        assert all(row[key] == item[key] for key in ('clip','rgb_sha256','gt_sha256','query_sha256'))
        values.setdefault(item['condition'], []).append(row['metrics'])
    assert len(values['uniform']) == len(values['texture']) == len(items) // 2
    summary = {c: {k: float(100*np.mean([v[metric] for v in rows]))
                   for k,metric in [('AJ','average_jaccard'),('OA','occlusion_accuracy'),
                                    ('delta_avg','average_pts_within_thresh')]}
               for c,rows in values.items()}
    write_json(out / 'summary.json', summary)
    return float(np.mean([s['AJ'] for s in summary.values()]))


def experiment(arm, folder, extend=False):
    previous=RESULTS/arm
    first=MILESTONES[-1] if extend else END
    milestones=(first,12*END,16*END) if extend else MILESTONES
    peak_lr=PEAK_LR/2 if extend else PEAK_LR
    parent=previous/f'step_{first}.pt' if extend else DST/arm/'latest.pt'
    manifest = VR / 'manifest/train.json'
    clips = json.loads(manifest.read_text())['clips']
    items = [json.loads(p.read_text()) for p in sorted(QUEUE.glob('*.json'))]
    dev, test = ([i for i in items if i['split'] == split] for split in ('development','evaluation'))
    sets = [{i['source_group'] for i in group} for group in (dev,test)]
    assert len(dev)==8 and len(test)==192 and list(map(len,sets))==[4,96] and sets[0].isdisjoint(sets[1])
    assert len(set(clips))==len(clips)==END and {c.split('_',1)[1] for c in clips}.isdisjoint(sets[0]|sets[1])
    design = dict(arm=arm, manifest=digest(manifest), parent_sha256=digest(parent), milestones=milestones,
                  schedule='cosine to zero, retain AdamW moments', peak_lr=peak_lr, batch=1,
                  training_hw=[256,256], frames=16, max_tracks=16, train_iters=4, eval_iters=6,
                  order_seed='42 + zero-based epoch', selection='highest development mean AJ, earliest on tie')
    if arm=='cog_alltracker':
        design.update(train_iters=3,eval_iters=3,eval_hw=[256,256],head='AllTracker',
                      encoder='CogVideoX-2B',fusion='shared Q/K projection and RGB channel concatenation')
    marker = folder/'design.json'
    if marker.exists():
        assert json.loads(marker.read_text()) == json.loads(json.dumps(design))
    else:
        write_json(marker, design)
    model,opt,_ = make_model(arm,True)
    params = [p for p in model.parameters() if p.requires_grad]
    latest = folder/'latest.pt'
    state = torch.load(latest if latest.exists() else parent, map_location='cpu',weights_only=True)
    assert set(model_state(model,arm)) == set(state['model'])
    if latest.exists():
        assert state['design']==design
    else:
        assert state['design']['manifest']==design['manifest'] and state['design']['arm']==arm
        assert len(state['history'])==first
    model.load_state_dict(state['model'],strict=False)
    opt.load_state_dict(state['optimizer'])
    history = state['history']
    del state
    start = len(history)
    for step in range(start, milestones[-1]+1):
        if step > start:
            epoch, pos = divmod(step-1,END)
            if step == start+1 or pos == 0:
                order = np.random.default_rng(42+epoch).permutation(END)
            name = clips[order[pos]]
            seed = 97000+step
            rgb,xy,vis = sample_vr(name,seed)
            if xy.shape[1] > 16:
                ids=np.random.default_rng(seed).choice(xy.shape[1],16,replace=False)
                xy,vis=xy[:,ids],vis[:,ids]
            torch.manual_seed(24000+step)
            np.random.seed(24000+step)
            model.train()
            model.dit_fnet.vae.eval()
            lr=peak_lr*.5*(1+math.cos(math.pi*(step-first-1)/(milestones[-1]-first-1)))
            for group in opt.param_groups:
                group['lr']=lr
            opt.zero_grad(set_to_none=True)
            loss=objective(model,(rgb,xy,vis))[0] if arm=='cog_alltracker' else dit_loss(model,rgb,xy,vis)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(params,1,error_if_nonfinite=True)
            opt.step()
            history.append(dict(step=step,clip=name,queries=xy.shape[1],lr=lr,loss=loss.item(),time=time.time()))
            if step==first+1 or step%62==0:
                save(latest,dict(design=design,history=history,model={k:v.cpu() for k,v in model_state(model,arm).items()},
                                 optimizer=opt.state_dict()))
                print(arm,history[-1],flush=True)
        if step in milestones:
            ckpt = parent if step==first else folder/f'step_{step}.pt'
            if step!=first and not ckpt.exists():
                os.link(latest,ckpt)
            target=folder/f'dev_{step}'
            if extend and step==first:
                prior_dev=previous/f'dev_{step}'
                assert json.loads((prior_dev/'checkpoint.json').read_text())==design['parent_sha256']
                if not target.exists():target.symlink_to(prior_dev,target_is_directory=True)
            else:
                score_split(model,dev,target,ckpt)
    scores={}
    for step in milestones:
        summary=json.loads((folder/f'dev_{step}/summary.json').read_text())
        scores[step]=float(np.mean([s['AJ'] for s in summary.values()]))
    best=max(milestones,key=scores.get)
    write_json(folder/'selection.json',dict(step=best,development_mean_AJ=scores))
    ckpt=parent if best==first else folder/f'step_{best}.pt'
    if extend and best==first and (previous/f'test_{first}/summary.json').exists():
        tested=previous/f'test_{first}'
        assert json.loads((tested/'checkpoint.json').read_text())==design['parent_sha256']
        summary=json.loads((tested/'summary.json').read_text())
    elif best==END:
        assert (DST/arm/'after/summary.json').is_file()
        assert all(json.loads(p.read_text())['sha256']==design['parent_sha256']
                   for p in ((DST/arm/'after')/(i['clip']+'.metrics') for i in test))
        summary=json.loads((DST/arm/'after/summary.json').read_text())
    else:
        state=torch.load(ckpt,map_location='cpu',weights_only=True)
        model.load_state_dict(state['model'],strict=False)
        del state
        out=folder/f'test_{best}'
        score_split(model,test,out,ckpt)
        summary=json.loads((out/'summary.json').read_text())
    write_json(folder/'result.json',dict(step=best,checkpoint_sha256=digest(ckpt),heldout=summary))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('arm',choices=['dit_fresh','dit_open','cog_alltracker'])
    parser.add_argument('--sixteen-passes',action='store_true')
    args=parser.parse_args()
    arm=args.arm
    folder=(RESULTS.with_name('dit_vr_sixteen_pass') if args.sixteen_passes else RESULTS)/arm
    folder.mkdir(parents=True,exist_ok=True)
    torch.set_num_threads(2)
    with (folder/'worker.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        if not (folder/'result.json').exists():
            experiment(arm,folder,args.sixteen_passes)
