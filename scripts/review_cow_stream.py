"""Memory scheduling of the official CoW windowed forward; identical frames/weights.

Keep the video and accumulated sparse outputs on CPU. Release aggregator tokens
immediately after feature extraction. No query reinitialization or token pruning.
"""
import time
import numpy as np
import torch
import torch.nn.functional as F

def stream(model,video,uv,dtype,validate=True):
    T,H,W,_=video.shape;grid=torch.from_numpy(uv/[W-1,H-1]*2-1).float()[None,:,None,:];tracks=[];scores=[];times=[];validation={}
    def sample(pred,offset=0):
        tr=pred['track'][0,offset:].to(dtype).float().cpu();vc=torch.stack([pred['vis'][0,offset:],pred['conf'][0,offset:]],1).to(dtype).float().cpu();g=grid.expand(len(tr),-1,-1,-1)
        tr=F.grid_sample(tr.permute(0,3,1,2),g,align_corners=True).squeeze(-1).permute(0,2,1)
        vc=F.grid_sample(vc,g,align_corners=True).squeeze(-1).permute(0,2,1)
        return tr.numpy(),(vc[...,0]*vc[...,1]).numpy()
    def window(start,end,mem):
        ids=[0]+mem+list(range(start,end));frames=torch.from_numpy(video[ids].copy()).permute(0,3,1,2)[None].cuda().to(dtype).contiguous()/255.
        tokens,patch=model.model.aggregator(frames);features=model.model.feature_extractor(tokens,frames,patch)
        del tokens,frames
        pred=model.model.tracking_head(features[:,1:],image_size=(H,W),first_frame_features=features[:,:1]);del features
        result=sample(pred,len(mem));del pred;return result
    if validate:
        count=min(T,4)
        x=torch.from_numpy(video[:count].copy()).permute(0,3,1,2).cuda().to(dtype)
        reference=sample(model(x));del x;torch.cuda.empty_cache()
        candidate=window(0,count,[])
        for a,b in zip(reference,candidate):
            assert np.isfinite(a).all() and np.isfinite(b).all()
            np.testing.assert_allclose(a,b,atol=.002,rtol=.0001)
        validation=dict(frames=count,official_windowed_vs_stream_max_track_difference=float(np.max(np.abs(reference[0]-candidate[0]))),official_windowed_vs_stream_max_score_difference=float(np.max(np.abs(reference[1]-candidate[1]))))
    for idx,(start,end) in enumerate(model.windowed.compute_windows(T)):
        mem=model.windowed.select_memory_frames(idx,start);torch.cuda.synchronize();t=time.perf_counter();tr,sc=window(start,end,mem);torch.cuda.synchronize();times.append(time.perf_counter()-t);tracks.append(tr);scores.append(sc);torch.cuda.empty_cache()
        print('CoW window complete',start,end,'memory',mem,flush=True)
    return np.concatenate(tracks),np.concatenate(scores),times,validation
