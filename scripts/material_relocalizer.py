"""Causal appearance-memory relocalizer. Reads RGB/features and predictions only.

No GT labels, event times or oracle coordinate selection. All thresholds fixed
in the dated development protocol. Nearby supports are not certified topology.
"""
import cv2
import numpy as np


def norm(x):
    return x/np.maximum(np.linalg.norm(x,axis=-1,keepdims=True),1e-8)


def sample(f,xy,wh):
    gh,gw=f.shape[:2];xy=np.atleast_2d(xy);uv=(xy+.5)/np.asarray(wh)*[gw,gh]-.5
    uv=np.clip(uv,[0,0],[gw-1,gh-1]);lo=np.floor(uv).astype(int);hi=np.minimum(lo+1,[gw-1,gh-1]);a=uv-lo
    out=(f[lo[:,1],lo[:,0]]*(1-a[:,0,None])*(1-a[:,1,None])+f[lo[:,1],hi[:,0]]*a[:,0,None]*(1-a[:,1,None])+f[hi[:,1],lo[:,0]]*(1-a[:,0,None])*a[:,1,None]+f[hi[:,1],hi[:,0]]*a[:,0,None]*a[:,1,None])
    return norm(out.astype(np.float32))


def pixel_grid(f,wh):
    y,x=np.mgrid[:f.shape[0],:f.shape[1]]
    return (np.c_[x.ravel(),y.ravel()]+.5)/[f.shape[1],f.shape[0]]*wh-.5


def distance(a,b,wh):
    return np.linalg.norm((np.asarray(a)-b)*256/wh,axis=-1)


def topk_separated(scores,xy,wh,k=5):
    order=np.argsort(-scores);chosen=[]
    for i in order:
        if all(distance(xy[i],xy[j],wh)>=8 for j in chosen):chosen.append(int(i))
        if len(chosen)==k:break
    return chosen


class MaterialRelocalizer:
    def __init__(self,feature,rgb,xy,wh,variant,start=0):
        self.wh=np.asarray(wh);self.variant=variant;self.memory=[];self.admissions=[]
        self.add(feature,rgb,xy,start,original=True)

    def add(self,f,rgb,xy,t,original=False):
        gh,gw=f.shape[:2];offset=np.array([[i,j] for j in (-1,0,1) for i in (-1,0,1) if i or j])*self.wh/[gw,gh]
        supports=np.clip(xy+offset,[0,0],self.wh-1);pts=np.vstack([xy,supports]);desc=sample(f,pts,self.wh)
        gray=cv2.resize(cv2.cvtColor(np.asarray(rgb),cv2.COLOR_RGB2GRAY),(256,256)).astype(np.float32)/255
        pt=(np.array(xy)+.5)*256/self.wh-.5;patch=cv2.getRectSubPix(gray,(9,9),tuple(pt.astype(float)))
        self.memory.append(dict(f=np.array(f,np.float32),points=pts,desc=desc,patch=patch,t=int(t),original=original))
        if len(self.memory)>9:self.memory.pop(1)
        self.admissions.append(int(t))

    def propose(self,f,rgb):
        flat=norm(np.asarray(f,np.float32).reshape(-1,f.shape[-1]));xy=pixel_grid(f,self.wh)
        gray=cv2.resize(cv2.cvtColor(np.asarray(rgb),cv2.COLOR_RGB2GRAY),(256,256)).astype(np.float32)/255
        proposals=[]
        for mi,m in enumerate(self.memory):
            sim=flat@m['desc'].T;ids=topk_separated(sim[:,0],xy,self.wh)
            support_xy=xy[sim[:,1:].argmax(0)]
            good=(sim[:,1:].max(0)>=.75)&((m['desc'][1:]@m['desc'][0])>=.65)
            affine=None;support_count=0
            if good.sum()>=3:
                affine,inliers=cv2.estimateAffine2D((m['points'][1:][good]*256/self.wh).astype(np.float32),(support_xy[good]*256/self.wh).astype(np.float32),method=cv2.RANSAC,ransacReprojThreshold=8,maxIters=100,confidence=.99)
                if affine is not None and not np.isfinite(affine).all():affine=None
                if affine is not None and inliers is not None:support_count=int(inliers.sum())
            for rank,i in enumerate(ids):
                pos=xy[i].copy();p256=(pos+.5)*256/self.wh-.5
                # Fixed local patch refinement; all templates/current image only.
                center=np.clip(np.rint(p256).astype(int),[12,12],[243,243]);crop=gray[center[1]-12:center[1]+13,center[0]-12:center[0]+13]
                response=cv2.matchTemplate(crop,m['patch'],cv2.TM_CCOEFF_NORMED);_,patch_score,_,loc=cv2.minMaxLoc(response)
                refined=(center-12+np.array(loc)+4+.5)*self.wh/256-.5
                if np.std(m['patch'])>.01 and patch_score>=.5:pos=refined
                feature=sample(f,pos,self.wh)[0];back_sim=m['f'].reshape(-1,f.shape[-1])@feature
                back=pixel_grid(m['f'],self.wh)[back_sim.argmax()];cycle=float(distance(back,m['points'][0],self.wh))
                geom=None
                if affine is not None:
                    expect=affine@np.r_[m['points'][0]*256/self.wh,1];geom=float(np.linalg.norm(pos*256/self.wh-expect))
                proposals.append(dict(x=float(pos[0]),y=float(pos[1]),cosine=float(sim[i,0]),cycle=cycle,patch_score=float(patch_score),memory=mi,reference_frame=m['t'],support_count=support_count,geometry_error=geom,rank=rank))
        proposals.sort(key=lambda v:v['cosine'],reverse=True)
        selected=[]
        for v in proposals:
            if all(distance([v['x'],v['y']],[u['x'],u['y']],self.wh)>=8 for u in selected):selected.append(v)
            if len(selected)==5:break
        first=selected[0];margin=first['cosine']-selected[1]['cosine'] if len(selected)>1 else 0.
        first['margin']=float(margin)
        accepted=first['cosine']>=.75 and margin>=.03 and first['cycle']<=8
        if self.variant=='support':accepted=accepted and first['support_count']>=3 and first['geometry_error'] is not None and first['geometry_error']<=8
        return np.array([first['x'],first['y']]),bool(accepted),selected

    def maybe_update(self,f,rgb,xy,t,visible,proposal,accepted):
        if self.variant=='fixed' or t%8 or not visible or not accepted:return False
        if distance(xy,proposal,self.wh)>4:return False
        self.add(f,rgb,xy,t);return True
