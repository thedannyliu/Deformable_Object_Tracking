"""TAPIP3D depth intervention with fixed dataset cameras and one shared input protocol."""
import argparse
import copy
import json
import os
import subprocess
from pathlib import Path
import sys
import time
import cv2
import numpy as np
import torch
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'external/TAPIP3D'))
import models
from utils.inference_utils import _inference_with_grid
from geometry_bridge import project, resize_matrix, transform_uv
from lift_cached_tracks import lift_sequence, sha


def main():
    p = argparse.ArgumentParser(); p.add_argument('--clip', required=True); p.add_argument('--geometry', required=True); p.add_argument('--output', required=True); p.add_argument('--query-xyz', help='Explicit common first-frame initialization with provenance in input metadata; never future reference')
    a = p.parse_args(); clip = Path(a.clip); out = Path(a.output); out.mkdir(parents=True, exist_ok=True)
    assert not (out/'predictions.npz').exists()
    rgb = np.load(clip/'rgb.npy'); meta = json.loads((clip/'metadata.json').read_text())
    qs = json.loads((clip/'queries.json').read_text()); query = np.array([[q['frame_id'], q['x'], q['y']] for q in qs], np.float32)
    g = np.load(a.geometry); d, k, e = [g[key].astype(np.float32) for key in ['depths', 'intrinsics', 'extrinsics']]
    assert np.isfinite(d).all() and (d >= 0).all() and (query[:, 0] == 0).all()
    T, H, W = d.shape
    xyz0, _, valid, _, _ = lift_sequence(query[None, :, 1:], d[:1], k[:1], e[:1], meta['working_wh'])
    query_policy='sampled from condition input; no GT query-depth injection'
    if a.query_xyz:
        xyz0=np.load(a.query_xyz)[None]
        assert xyz0.shape==(1,len(query),3) and np.isfinite(xyz0).all()
        initial_uv,_=project(xyz0,k[:1],e[:1])
        initial_uv=transform_uv(initial_uv,np.linalg.inv(resize_matrix(meta['working_wh'],[W,H])))
        np.testing.assert_allclose(initial_uv[0],query[:,1:],atol=1e-3,rtol=0)
        query_policy='explicit common first-frame 3D initialization; provenance in input_metadata; no future material reference; source '+a.query_xyz
    else:
        assert valid.all(), 'Invalid initial depth: use the shared, predeclared query subset'
    torch.manual_seed(0); torch.set_num_threads(int(os.environ.get('SLURM_CPUS_PER_TASK',8)))
    ck = torch.load(ROOT/'checkpoints/tapip3d_final.pth', map_location='cpu', weights_only=False)
    cfg = copy.deepcopy(ck['cfg']); cfg['model']['encoder']['pretrained'] = False
    model = models.from_config(cfg['model'], image_size=cfg['train_dataset']['resolution'])
    model.load_state_dict(ck['weight'], strict=True); del ck
    model.set_eval_mode('raw'); model.set_image_size((H, W)); model = model.cuda().eval()
    video = np.stack([cv2.resize(f, (W,H)) for f in rgb])
    tensors = [torch.from_numpy(v).float().cuda() for v in [d, k, e]]
    v = torch.from_numpy(video).permute(0,3,1,2).float().cuda()/255
    q = torch.from_numpy(np.c_[np.zeros(len(query)), xyz0[0]].astype(np.float32)).cuda()
    positive = d[d > 0]; q25,q75 = np.quantile(positive,[.25,.75])
    roi = torch.tensor([1e-7, q75+1.5*(q75-q25)], device='cuda', dtype=torch.float32)
    torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize(); start = time.perf_counter()
    with torch.inference_mode(), torch.autocast('cuda', dtype=torch.bfloat16):
        pred,_ = _inference_with_grid(model=model, video=v[None], depths=tensors[0][None], intrinsics=tensors[1][None], extrinsics=tensors[2][None], query_point=q[None], num_iters=6, grid_size=16, depth_roi=roi)
    torch.cuda.synchronize(); seconds = time.perf_counter()-start
    xyz = pred.coords[0].float().cpu().numpy(); score = pred.visibs[0].float().sigmoid().cpu().numpy()
    uv,z = project(xyz,k,e); uv = transform_uv(uv,np.linalg.inv(resize_matrix(meta['working_wh'],[W,H])))
    visible = (score >= .9) & np.isfinite(xyz).all(-1) & (z>0)
    np.savez_compressed(out/'predictions.npz', tracks=uv, coords_world=xyz, visible=visible, visibility_score=score, point_ids=np.array([q['point_id'] for q in qs]), queries=query)
    result = dict(model='TAPIP3D fixed-camera depth intervention', geometry=a.geometry, input_metadata=meta, seconds=seconds,
                  peak_gpu_gib=torch.cuda.max_memory_allocated()/2**30, gpu=torch.cuda.get_device_name(), job_id=os.environ.get('SLURM_JOB_ID'),
                  filtering='none; zero-depth pixels remain invalid', query_depth=query_policy,
                  checkpoint_sha256=sha(ROOT/'checkpoints/tapip3d_final.pth'),
                  repo_commit=subprocess.check_output(['git','-C',str(ROOT/'external/TAPIP3D'),'rev-parse','HEAD'],text=True).strip(),
                  runner_sha256=sha(Path(__file__)),allocated_cpu_threads=int(os.environ.get('SLURM_CPUS_PER_TASK',8)),
                  support_grid=16, num_iters=6, precision='bf16 autocast', depth_roi=roi.cpu().tolist())
    (out/'run.json').write_text(json.dumps(result,indent=2)); print(json.dumps(result),flush=True)


if __name__ == '__main__': main()
