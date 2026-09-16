"""VGGT sparse-global / dense-local geometry cache; explicit paper reconstruction choices."""
import argparse, gc, hashlib, json, os, subprocess, sys, time
from pathlib import Path
import cv2, numpy as np, torch
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'external/vggt'))
from vggt.models.vggt import VGGT
from vggt.utils.pose_enc import pose_encoding_to_extri_intri
from geometry_bridge import align_camera_poses, resize_matrix

def main():
    p=argparse.ArgumentParser();p.add_argument('--clip',required=True);p.add_argument('--output',required=True)
    p.add_argument('--chunk-size',type=int,default=32);p.add_argument('--max-frames',type=int)
    a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    assert not (out/'geometry.npz').exists(),'Use a new output or the existing cache; do not overwrite completed geometry'
    rgb=np.load(Path(a.clip)/'rgb.npy',mmap_mode='r');rgb=rgb[:a.max_frames] if a.max_frames else rgb
    T,H,W,_=rgb.shape;vw=518;vh=round(H*(vw/W)/14)*14;assert vh<=518,'This adapter currently supports landscape without crop'
    tw=512;th=round(H*tw/W/4)*4
    torch.manual_seed(0);torch.set_num_threads(int(os.environ.get('SLURM_CPUS_PER_TASK',8)))
    chunks=[(s,min(T,s+a.chunk_size)) for s in range(0,T,a.chunk_size)]
    anchors=sorted(set(t for s,e in chunks for t in [s,(s+e-1)//2,e-1]))
    ckpt=ROOT/'checkpoints/vggt_model.pt'
    model=VGGT();model.load_state_dict(torch.load(ckpt,map_location='cpu',weights_only=True),strict=True)
    # Depth/camera only; query tracking is TAPIP3D, not VGGT's track head.
    model.point_head=None;model.track_head=None;model=model.cuda().eval()
    stats=[]
    @torch.inference_mode()
    def forward(indices,tag):
        x=np.stack([np.asarray(Image.fromarray(np.asarray(rgb[i])).resize((vw,vh),Image.Resampling.BICUBIC)) for i in indices])
        tensor=torch.from_numpy(x).permute(0,3,1,2).float().cuda()/255
        torch.cuda.reset_peak_memory_stats();torch.cuda.synchronize();start=time.perf_counter()
        with torch.autocast('cuda',dtype=torch.bfloat16):result=model(tensor)
        e,k=pose_encoding_to_extri_intri(result['pose_enc'],(vh,vw))
        ext=np.repeat(np.eye(4,dtype=np.float32)[None],len(indices),axis=0);ext[:,:3]=e[0].float().cpu().numpy()
        ret=(ext,k[0].float().cpu().numpy(),result['depth'][0,...,0].float().cpu().numpy(),result['depth_conf'][0].float().cpu().numpy())
        torch.cuda.synchronize();stats.append(dict(pass_id=tag,frames=len(indices),seconds=time.perf_counter()-start,peak_gib=torch.cuda.max_memory_allocated()/2**30))
        print(json.dumps(stats[-1]),flush=True);del result,tensor;gc.collect();torch.cuda.empty_cache();return ret
    ge,gk,gd,gconf=forward(anchors,'global_sparse')
    np.savez_compressed(out/'global_anchors.npz',frame_ids=anchors,extrinsics=ge,intrinsics=gk,depths=gd,confidence=gconf)
    common_k=gk.mean(0);resize=resize_matrix([vw,vh],[tw,th]);tracker_k=resize@common_k
    depths=np.empty((T,th,tw),np.float32);conf=depths.copy();extrinsics=np.empty((T,4,4),np.float32)
    alignments=[]
    for ci,(s,e) in enumerate(chunks):
        ce,ck,cd,cc=forward(list(range(s,e)),f'local_{ci}')
        shared=[t for t in anchors if s<=t<e];li=[t-s for t in shared];gi=[anchors.index(t) for t in shared]
        transform,residual=align_camera_poses(ce[li],ge[gi])
        aligned=ce@np.linalg.inv(transform)
        ratios=[float(np.median(gd[g][::4,::4]/np.maximum(cd[l][::4,::4],1e-8))) for l,g in zip(li,gi)]
        # Do not silently add Sim(3)/depth scale correction to the paper's SE(3) recipe.
        diag=dict(chunk=ci,start=s,end=e,anchors=shared,local_to_global=transform.tolist(),pose_residual=residual.tolist(),anchor_global_over_local_depth_median=ratios)
        alignments.append(diag);print('alignment',json.dumps(diag),flush=True)
        np.savez_compressed(out/f'local_{ci:03d}.npz',frame_ids=np.arange(s,e),extrinsics_local=ce,intrinsics_local=ck,depths=cd,confidence=cc,local_to_global=transform)
        extrinsics[s:e]=aligned
        for j in range(e-s):depths[s+j]=cv2.resize(cd[j],(tw,th));conf[s+j]=cv2.resize(cc[j],(tw,th))
    assert np.isfinite(depths).all() and (depths>0).all() and np.isfinite(extrinsics).all()
    meta=dict(input_metadata=json.loads((Path(a.clip)/'metadata.json').read_text()),frames=T,chunk_size=a.chunk_size,chunks=chunks,anchor_frames=anchors,
              vggt_wh=[vw,vh],tracker_wh=[tw,th],source_wh=[W,H],intrinsic_global_vggt=common_k.tolist(),
              geometry='VGGT global sparse + local dense; one averaged global K; SE(3) camera-pose alignment; no metric calibration',
              limitations=['mu0-style reconstruction, not released TraceExtract','chunk length and 3 anchors/chunk are explicit audit choices','SE(3) cannot correct monocular scale differences; ratios logged, not tuned to GT'],
              pixel_resize='half-pixel centers for PIL/OpenCV resizing, all transforms explicit',alignment=alignments,passes=stats,
              vggt_commit=subprocess.check_output(['git','-C',str(ROOT/'external/vggt'),'rev-parse','HEAD'],text=True).strip(),checkpoint_sha256=hashlib.sha256(ckpt.read_bytes()).hexdigest())
    np.savez_compressed(out/'geometry.npz',depths=depths,depth_confidence=conf,intrinsics=np.repeat(tracker_k[None],T,axis=0).astype(np.float32),extrinsics=extrinsics)
    (out/'geometry.json').write_text(json.dumps(meta,indent=2));print('GEOMETRY COMPLETE',str(out),flush=True)

if __name__=='__main__':main()
