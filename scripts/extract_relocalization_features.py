"""Per-frame DINO descriptors from RGB only; evaluation GT never read."""
import argparse,sys,time,subprocess
from pathlib import Path
import cv2,numpy as np,torch
from event_diagnostics import ROOT,read_json,write_json,sha

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--clip',type=Path,required=True);p.add_argument('--queries',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise ValueError('Preserve prior feature cache')
    a.output.mkdir(parents=True);rgb=np.load(a.clip/'rgb.npy',mmap_mode='r');qs=read_json(a.queries);start=min(q['frame_id'] for q in qs);T,H,W=rgb.shape[:3]
    torch.set_num_threads(4);torch.manual_seed(0);torch.cuda.reset_peak_memory_stats();tic=time.perf_counter();w=518;h=round(H/W*w/14)*14;gh,gw=h//14,w//14
    model=torch.hub.load(str(ROOT/'external/dinov2'),'dinov2_vitb14',source='local',pretrained=False);ck=ROOT/'checkpoints/dinov2_vitb14_pretrain.pth';model.load_state_dict(torch.load(ck,map_location='cpu',weights_only=True),strict=True);model=model.cuda().eval()
    cache=np.lib.format.open_memmap(a.output/'features.npy',mode='w+',dtype=np.float16,shape=(T-start,gh,gw,768))
    with torch.inference_mode():
        for s in range(start,T,4):
            ims=np.stack([cv2.resize(np.array(rgb[t]),(w,h)) for t in range(s,min(s+4,T))]);x=torch.from_numpy(ims).permute(0,3,1,2).cuda().float()/255
            x=(x-torch.tensor([.485,.456,.406],device='cuda')[None,:,None,None])/torch.tensor([.229,.224,.225],device='cuda')[None,:,None,None]
            f=torch.nn.functional.normalize(model.forward_features(x)['x_norm_patchtokens'].float(),dim=-1)
            cache[s-start:s-start+len(ims)]=f.reshape(len(ims),gh,gw,768).cpu().numpy();cache.flush()
            if (s-start)%100==0:print('DINO features',s,T,flush=True)
    torch.cuda.synchronize();write_json(a.output/'run.json',dict(start=start,frames=T,working_wh=[W,H],feature_hw=[gh,gw],input_hw=[h,w],checkpoint_sha256=sha(ck),rgb_sha256=sha(a.clip/'rgb.npy'),query_sha256=sha(a.queries),precision='FP32 extraction; FP16 storage',temporal_access='single-frame features, no temporal/future input',repo_commit=subprocess.check_output(['git','-C',str(ROOT/'external/dinov2'),'rev-parse','HEAD'],text=True).strip(),wall_seconds=time.perf_counter()-tic))
