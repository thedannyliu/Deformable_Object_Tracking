"""Unmodified upstream TAP-Vid metric function, with explicit reference-mask packing."""
import ast
from functools import lru_cache
import hashlib
from pathlib import Path
from typing import Mapping
import numpy as np

_CHECKOUT=Path(__file__).resolve().parents[2]/'external/tapnet/tapnet/tapvid/evaluation_datasets.py'
# Byte-identical vendored copy (same SHA256 check below), so a fresh clone can score without tapnet.
_VENDORED=Path(__file__).resolve().parent/'third_party/tapnet/evaluation_datasets.py'
SOURCE=_CHECKOUT if _CHECKOUT.exists() else _VENDORED
SOURCE_SHA256='90cd01e53e23f6d489d3a6cd840cfd93fed4c1a6f4a0dfd373933cc164f0e570'


@lru_cache(None)
def official_function(name='compute_tapvid_metrics'):
    # Load the exact function AST without importing unrelated TensorFlow dataset readers.
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest()==SOURCE_SHA256, 'Upstream scorer changed; audit required'
    tree=ast.parse(SOURCE.read_text())
    assert name in ['compute_tapvid_metrics','sample_queries_first']
    node=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name==name)
    namespace={'np':np,'Mapping':Mapping}
    exec(compile(ast.Module(body=[node],type_ignores=[]),str(SOURCE),'exec'),namespace)
    return namespace[name]


def provenance():
    return dict(source=str(SOURCE),sha256=hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
                repo_commit='c2cbab81cc06092b5f05bfe2da7bfec54e2079c9',
                function='compute_tapvid_metrics',function_body='unmodified upstream AST',
                query_mode='first',normalization='256x256',
                unknown_policy='Unknown references excluded by labeled-sample packing only when needed; no inference changes')


def score(gt,pred,queries,wh):
    fn=official_function();ref=np.asarray(gt['tracks'],float)*[256/wh[0],256/wh[1]]
    tracks=np.asarray(pred['tracks'],float)*[256/wh[0],256/wh[1]]
    visible=np.asarray(gt['visible'],bool);pv=np.asarray(pred['visible'],bool)
    q=np.array(queries,float);q[:,1:]*=[256/wh[0],256/wh[1]]
    q=q[:,[0,2,1]]
    known=np.asarray(gt['visibility_labeled'],bool)
    position=np.asarray(gt['position_labeled'],bool)
    after=np.arange(len(ref))[:,None]>queries[None,:,0]
    if known.all() and position.all():
        with np.errstate(divide='ignore',invalid='ignore'):
            raw=fn(q[None],~visible.T[None],ref.transpose(1,0,2)[None],
                   ~pv.T[None],tracks.transpose(1,0,2)[None],'first')
        adapter='none; original complete trajectory arrays'
    else:
        # All TAP-Vid metrics are sample-count reductions. Each labeled post-query
        # sample is packed into its own two-frame track; frame0 is excluded by the
        # unchanged official first-query rule. This changes only scoring layout.
        def packed(mask):
            a=ref[mask];b=tracks[mask];v=visible[mask];p=pv[mask];n=len(a)
            if not n:return None
            rq=np.zeros((1,n,3));rg=np.repeat(a[None,:,None,:],2,axis=2)
            rp=np.repeat(b[None,:,None,:],2,axis=2)
            go=np.repeat((~v)[None,:,None],2,axis=2);po=np.repeat((~p)[None,:,None],2,axis=2)
            with np.errstate(divide='ignore',invalid='ignore'):
                return fn(rq,go,rg,po,rp,'first')
        raw=packed(after&known&(~visible|position))
        oa=packed(after&known)
        if raw is None:
            raw={k:np.array([np.nan]) for k in ['average_jaccard','average_pts_within_thresh','occlusion_accuracy']+
                 [f'{name}_{t}' for name in ['pts_within','jaccard'] for t in [1,2,4,8,16]]}
        raw['occlusion_accuracy']=np.array([np.nan]) if oa is None else oa['occlusion_accuracy']
        adapter='reference-valid sample packing; explicit deviation from native dense trajectory input'
    result={k:float(v[0]) if np.isfinite(v[0]) else None for k,v in raw.items()}
    result['scoring_adapter']=adapter
    result['excluded_unknown_postquery_samples']=int((after&~known).sum())
    return result
