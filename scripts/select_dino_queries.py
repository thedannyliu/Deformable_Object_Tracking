"""Paper-inspired DINOv2 entity sampling with explicit, frozen reconstruction choices.
No reference CSV read. Human query JSON provides only the shared initialization frame;
point coordinates are used AFTER selection for coverage diagnostics and probe assembly.
"""
import argparse,hashlib,json,subprocess
from pathlib import Path
import cv2,numpy as np,torch
from scipy.optimize import linear_sum_assignment
ROOT=Path(__file__).resolve().parents[1]
def kmeans(x,k,seed):
 rng=np.random.default_rng(seed);centers=[x[rng.integers(len(x))]]
 for _ in range(1,k):
  dist=np.maximum(0,1-x@np.stack(centers).T).min(1);centers.append(x[int(np.argmax(dist))])
 centers=np.stack(centers)
 for _ in range(20):
  labels=(x@centers.T).argmax(1);new=np.stack([x[labels==j].mean(0) if np.any(labels==j) else centers[j] for j in range(k)])
  new/=np.maximum(np.linalg.norm(new,axis=1,keepdims=True),1e-8)
  if np.allclose(new,centers,atol=1e-5):break
  centers=new
 return labels,centers

def sample_points(labels,xy,budget,k):
 sizes=np.bincount(labels,minlength=k);quota=np.minimum(sizes,2);remaining=budget-int(quota.sum())
 while remaining>0:
  eligible=quota<sizes
  if not eligible.any():break
  ratio=np.where(eligible,sizes/(quota+1),-1);quota[ratio.argmax()]+=1;remaining-=1
 chosen=[]
 for j,num in enumerate(quota):
  ids=np.flatnonzero(labels==j)
  if not num:continue
  coords=xy[ids];first=np.argmin(((coords-coords.mean(0))**2).sum(1));local=[first];d=((coords-coords[first])**2).sum(1)
  for _ in range(1,num):
   nxt=int(d.argmax());local.append(nxt);d=np.minimum(d,((coords-coords[nxt])**2).sum(1));d[local]=-1
  chosen.extend(ids[local].tolist())
 return np.array(chosen),quota

def main():
 p=argparse.ArgumentParser();p.add_argument('--clip',required=True);p.add_argument('--queries',required=True);p.add_argument('--output',required=True);a=p.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
 assert not (out/'selection.json').exists(),'Use a new selection directory'
 meta=json.load(open(Path(a.clip)/'metadata.json'));human=json.load(open(a.queries));qset={q['frame_id'] for q in human};assert len(qset)==1;qframe=qset.pop()
 rgb=np.load(Path(a.clip)/'rgb.npy',mmap_mode='r');T,H,W=rgb.shape[:3];w=518;h=round(H/W*w/14)*14;gw,gh=w//14,h//14;k=12;budget=64
 frames=sorted(set(t for s in range(qframe,T,32) for t in [s,(s+min(s+32,T)-1)//2,min(s+32,T)-1]))
 torch.set_num_threads(8);torch.manual_seed(0)
 model=torch.hub.load(str(ROOT/'external/dinov2'),'dinov2_vitb14',source='local',pretrained=False)
 ckpt=ROOT/'checkpoints/dinov2_vitb14_pretrain.pth';model.load_state_dict(torch.load(ckpt,map_location='cpu',weights_only=True),strict=True);model=model.cuda().eval()
 features=[]
 with torch.inference_mode():
  for s in range(0,len(frames),4):
   batch=np.stack([cv2.resize(np.array(rgb[t]),(w,h)) for t in frames[s:s+4]])
   x=torch.from_numpy(batch).permute(0,3,1,2).cuda().float()/255;x=(x-torch.tensor([.485,.456,.406],device='cuda')[None,:,None,None])/torch.tensor([.229,.224,.225],device='cuda')[None,:,None,None]
   f=model.forward_features(x)['x_norm_patchtokens'].float();f=torch.nn.functional.normalize(f,dim=-1);features.extend(f.cpu().numpy())
   print('features',min(s+4,len(frames)),len(frames),flush=True)
 del model;torch.cuda.empty_cache();labels_all=[];centers_all=[]
 for i,f in enumerate(features):
  labels,centers=kmeans(f,k,0)
  if i:
   prev=labels_all[-1];pc=centers_all[-1];iou=np.zeros((k,k))
   for old in range(k):
    for new in range(k):
     a1=prev==old;b1=labels==new;iou[old,new]=(a1&b1).sum()/max(1,(a1|b1).sum())
   score=.5*(pc@centers.T)+.5*iou;r,c=linear_sum_assignment(-score);lut=np.empty(k,int);lut[c]=r;labels=lut[labels];ordered=np.empty_like(centers);ordered[r]=centers[c];centers=ordered
  labels_all.append(labels);centers_all.append(centers)
 yy,xx=np.mgrid[:gh,:gw];xy=np.c_[((xx.ravel()+.5)*14)*W/w-.5,((yy.ravel()+.5)*14)*H/h-.5]
 selected,quotas=sample_points(labels_all[0],xy,budget,k);auto=[]
 for j,index in enumerate(selected):
  auto.append({'point_id':f'd{j:03d}','frame_id':qframe,'x':float(xy[index,0]),'y':float(xy[index,1]),'role':'object','description':f'Automatic patch center; cluster {int(labels_all[0][index])}; semantic object status unverified','clip_id':meta['clip_id'],'protocol_id':meta['protocol_id'],'source_sha256':meta['source_sha256'],'cluster_id':int(labels_all[0][index])})
 (out/'auto_queries.json').write_text(json.dumps(auto,indent=2));(out/'probe_queries.json').write_text(json.dumps(human+auto,indent=2))
 np.savez_compressed(out/'clusters.npz',frame_ids=frames,labels=np.stack(labels_all).reshape(-1,gh,gw),centers=np.stack(centers_all),selected_patch_ids=selected)
 humanxy=np.array([[q['x'],q['y']] for q in human]);dist=np.linalg.norm((humanxy[:,None]-xy[selected][None])*[256/W,256/H],axis=-1).min(1)
 info={'clip_id':meta['clip_id'],'status':'paper-inspired reconstruction; NOT official TraceExtract','paper':'https://arxiv.org/html/2606.13769v1#A1','official_release_status':'TraceExtract listed coming soon in official TRAINING.md on 2026-09-07',
 'dino_model':'dinov2_vitb14','checkpoint_sha256':hashlib.sha256(ckpt.read_bytes()).hexdigest(),'repo_commit':subprocess.check_output(['git','-C',str(ROOT/'external/dinov2'),'rev-parse','HEAD'],text=True).strip(),
 'source_sha256':meta['source_sha256'],'protocol_id':meta['protocol_id'],'input_hw':[h,w],'representative_frames':frames,'clusters':k,'budget':budget,'quotas':quotas.tolist(),'query_frame':qframe,
 'choices_not_specified_in_paper':'ViT-B/14; aspect-preserved 518-wide resize; spherical kmeans K12; cosine/IoU matching weights .5/.5; N64; minimum2; seed0',
 'deviations':'All queries initialized at common human query time for paired support test, not per-entity high-visibility frames or per-chunk replenishment. Later representative-frame matches are diagnostics only; they do not change the initial selection. No task-object mask or saliency model; background clusters retained. No captioning or arc-length resampling.',
 'human_data_use':'Only common query time used before automatic selection; no reference CSV or future GT read. Human points appended as unchanged probes only in separate paired run.',
 'coverage_diagnostic':{'meaning':'Nearest automatic QUERY distance to annotated landmarks, not trajectory accuracy or full object-mask coverage','distance_256':dist.tolist(),'fraction_within':{str(t):float((dist<t).mean()) for t in [4,8,16]}}}
 (out/'selection.json').write_text(json.dumps(info,indent=2));im=np.array(rgb[qframe])
 palette=np.array([[int(x) for x in c] for c in np.random.default_rng(1).integers(40,255,(k,3))],np.uint8)
 mask=cv2.resize(palette[labels_all[0].reshape(gh,gw)],(W,H),interpolation=cv2.INTER_NEAREST);clusterim=cv2.addWeighted(im,.65,mask,.35,0)
 for j in selected:
  pt=tuple(np.rint(xy[j]).astype(int));cv2.circle(clusterim,pt,3,(255,255,255),-1)
 for q in human:cv2.circle(clusterim,(round(q['x']),round(q['y'])),7,(20,255,100),2)
 cv2.imwrite(str(out/'selection_overlay.jpg'),cv2.cvtColor(clusterim,cv2.COLOR_RGB2BGR));print('SELECTION COMPLETE',meta['clip_id'],len(auto),flush=True)
if __name__=='__main__':main()
