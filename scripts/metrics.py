"""Sparse-reference TAP-style metrics. Shapes T,N,2 and T,N.
Query frames excluded. GT masks determine the denominator; missing tracks fail PCK.
"""
import numpy as np
METRIC_PROTOCOL = 'sparse-tapvid-first-v1'

def evaluate(gt,gt_visible,pred,pred_visible,query_frames,width,height,position_labeled=None,visibility_labeled=None):
 gt=np.asarray(gt,float);pred=np.asarray(pred,float);gv=np.asarray(gt_visible,bool);pv=np.asarray(pred_visible,bool)
 assert gt.shape==pred.shape and gt.shape[:-1]==gv.shape==pv.shape and gt.shape[-1]==2
 assert width>0 and height>0
 q=np.asarray(query_frames);assert q.shape==(gt.shape[1],) and np.all(q>=0) and np.all(q<gt.shape[0])
 after=np.arange(len(gt))[:,None]>q[None,:]
 pl=np.isfinite(gt).all(-1) if position_labeled is None else np.asarray(position_labeled,bool)
 vl=np.ones_like(gv) if visibility_labeled is None else np.asarray(visibility_labeled,bool)
 assert not np.any(pl & ~np.isfinite(gt).all(-1))
 pos=after & vl & gv & pl
 joint=after & vl & (~gv | pl)
 vismask=after & vl
 finite=np.isfinite(pred).all(-1)
 e=np.linalg.norm((pred-gt)*[256/width,256/height],axis=-1)
 e[~finite]=np.inf
 def avg(x,mask):return float(np.mean(x[mask])) if np.any(mask) else None
 def div(x,y):return float(x/y) if y else None
 pck={str(t):avg(e<t,pos) for t in [1,2,4,8,16]}
 aj={}
 for t in [1,2,4,8,16]:
  correct=(e<t)&gv
  tp=np.count_nonzero(correct & pv & joint)
  fp=np.count_nonzero(pv & (~gv | ~correct) & joint)
  aj[str(t)]=div(tp,np.count_nonzero(gv & joint)+fp)
 return {'metric_protocol':METRIC_PROTOCOL,'delta_avg':float(np.mean(list(pck.values()))) if np.any(pos) else None,
 'average_jaccard':float(np.mean(list(aj.values()))) if all(v is not None for v in aj.values()) else None,
 'pck':pck,'jaccard':aj,'epe_256_finite':avg(e,pos&finite),'p90_epe_256_finite':float(np.percentile(e[pos&finite],90)) if np.any(pos&finite) else None,
 'missing_rate':avg(~finite,pos),'occlusion_accuracy':avg(pv==gv,vismask),
 'false_visible_rate':avg(pv,vismask&~gv),'pred_visible_recall':avg(pv,vismask&gv),
 'position_count':int(pos.sum()),'visibility_count':int(vismask.sum()),'joint_count':int(joint.sum())}
