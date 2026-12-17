"""Audit the four one-pass training records without loading an optimizer onto a GPU."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from cloth_paths import CLOTH_STORAGE
import hashlib
import json

import numpy as np
import torch

RESULTS=CLOTH_STORAGE / 'results/vr_adaptation_496'
manifest=json.loads((RESULTS.parents[1]/'data/VR_Folding_train/manifest/train.json').read_text())['clips']
expected=[manifest[i] for i in np.random.default_rng(42).permutation(496)]
reference=None
report={}
for arm in ('wan_hard4','wan_five_radii','dit_fresh','dit_open'):
    path=RESULTS/arm/'latest.pt'
    state=torch.load(path,map_location='cpu',weights_only=True,mmap=True)
    history=state['history']
    assert [x['step'] for x in history]==list(range(1,497))
    assert [x['clip'] for x in history]==expected
    assert np.isfinite([r['loss'] for r in history]).all()
    draws=[(r['clip'],r['queries']) for r in history]
    if reference is None:reference=draws
    assert reference==draws
    report[arm]=dict(updates=len(history),unique_clips=len(set(expected)),first_to_last_seconds=round(history[-1]['time']-history[0]['time'],2),
                     devices=sorted({r['gpu'] for r in history}),design=state['design'],matched_draw_hash=hashlib.sha256(json.dumps(draws).encode()).hexdigest())
out=RESULTS/'training_audit.json'
tmp=out.with_suffix('.tmp')
tmp.write_text(json.dumps(report,indent=2));tmp.replace(out)
print(json.dumps(report,indent=2))
