"""CPU-only loading checks against the pinned, unmodified official dataset parser."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import sys
import time

P = Path('/storage/ice1/2/9/eliu354/Projects/Deformable-Tracking')
D = Path('/storage/ice-shared/cs8803dml/Deformable-Tracking')
sys.path.insert(0, str(P/'external/co-tracker'))
import torch
from cotracker.datasets.kubric_movif_dataset import KubricMovifDataset

torch.set_num_threads(1)
parser = argparse.ArgumentParser()
parser.add_argument('--ids', nargs='+', required=True)
parser.add_argument('--expected-count', type=int)
parser.add_argument('--seq-len', type=int, default=24)
args = parser.parse_args()
root = D/'data/CoTracker3_Kubric/train'
dataset = KubricMovifDataset(str(root), crop_size=(384,512), seq_len=args.seq_len,
                            traj_per_sample=768, use_augs=False, split='train')
dataset.seq_names.sort()
if args.expected_count is not None:
    assert len(dataset) == args.expected_count
rows = []
for seq in args.ids:
    sample, gotit = dataset.getitem_helper(dataset.seq_names.index(seq))
    assert gotit, 'Official dataset parser rejected '+seq
    assert tuple(sample.video.shape) == (args.seq_len,3,384,512), sample.video.shape
    assert tuple(sample.trajectory.shape) == (args.seq_len,768,2), sample.trajectory.shape
    assert tuple(sample.visibility.shape) == (args.seq_len,768), sample.visibility.shape
    assert torch.isfinite(sample.video).all() and torch.isfinite(sample.trajectory).all()
    rows.append({'sequence_id':seq, 'accepted':True, 'video_shape':list(sample.video.shape),
                 'trajectory_shape':list(sample.trajectory.shape),
                 'visibility_shape':list(sample.visibility.shape),
                 'visible_fraction':float(sample.visibility.float().mean()),
                 'device':str(sample.video.device)})
    print('OFFICIAL PARSER PASSED', seq, json.dumps(rows[-1]), flush=True)
source = json.loads((P/'metadata/official_parser_source.json').read_text())
receipt = {'status':'passed','time_unix':time.time(),'dataset_root':str(root),
           'dataset_count_at_check':len(dataset),'requested_seq_len':args.seq_len,'samples':rows,'torch_version':torch.__version__,
           'parser_source':source, 'inference_or_training_run':False}
file = D/'metadata'/('official_loader_check_'+'_'.join(args.ids)+'.json')
file.write_text(json.dumps(receipt,indent=2))

