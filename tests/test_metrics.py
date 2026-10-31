import sys,ast
from pathlib import Path
from typing import Mapping
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tracking_benchmark.evaluation.metrics import evaluate

def test_perfect_offset_missing_and_false_visible():
 g=np.zeros((4,1,2));v=np.array([[1],[1],[1],[0]],bool)
 r=evaluate(g,v,g,v,[0],256,256);assert r['delta_avg']==1 and r['average_jaccard']==1
 p=g.copy();p[1:,0,0]=5
 r=evaluate(g,v,p,v,[0],256,256);assert r['delta_avg']==.4
 p[:]=np.nan
 r=evaluate(g,v,p,v,[0],256,256);assert r['delta_avg']==0 and r['missing_rate']==1 and r['epe_256_finite'] is None
 r=evaluate(g,v,g,np.ones_like(v),[0],256,256);assert np.isclose(r['average_jaccard'],2/3)

def test_ambiguous_unlabeled_query_and_scaling():
 g=np.zeros((4,1,2));v=np.ones((4,1),bool);p=g.copy();p[0]=1000;p[1,0,0]=8
 r=evaluate(g,v,p,v,[0],512,256,visibility_labeled=np.array([[1],[1],[0],[0]],bool))
 assert r['position_count']==1 and r['delta_avg']==.4 # exactly 4 px; strict threshold

def test_official_metric_parity_randomized():
 source=Path(__file__).resolve().parents[1]/'external/tapvid_evaluation_datasets.py'
 if not source.exists():source=source.parent/'tapnet/tapnet/tapvid/evaluation_datasets.py'
 if not source.exists():pytest.skip('Requires pinned external/tapnet metric source')
 tree=ast.parse(source.read_text());node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='compute_tapvid_metrics')
 ns={'np':np,'Mapping':Mapping};exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),ns)
 rng=np.random.default_rng(17);T,N=25,8;g=rng.uniform(0,256,(T,N,2));p=g+rng.normal(0,5,g.shape)
 v=rng.random((T,N))>.3;pv=rng.random((T,N))>.2;q=np.arange(N)
 ours=evaluate(g,v,p,pv,q,256,256)
 queries=np.stack([q,g[q,np.arange(N),1],g[q,np.arange(N),0]],-1)[None]
 ref=ns['compute_tapvid_metrics'](queries,~v.T[None],g.transpose(1,0,2)[None],~pv.T[None],p.transpose(1,0,2)[None],'first')
 assert np.isclose(ours['delta_avg'],ref['average_pts_within_thresh'][0])
 assert np.isclose(ours['average_jaccard'],ref['average_jaccard'][0])
 assert np.isclose(ours['occlusion_accuracy'],ref['occlusion_accuracy'][0])

def test_hidden_predictions_cannot_shrink_position_denominator():
 g=np.zeros((5,1,2));v=np.array([[1],[1],[1],[0],[1]],bool)
 vl=np.array([[1],[1],[1],[1],[0]],bool)
 p=g.copy();p[2]=np.nan
 hidden=np.zeros_like(v);visible=np.ones_like(v)
 a=evaluate(g,v,p,hidden,[0],256,256,visibility_labeled=vl)
 b=evaluate(g,v,p,visible,[0],256,256,visibility_labeled=vl)
 assert a['position_count']==b['position_count']==2
 assert a['delta_avg']==b['delta_avg']==.5 and a['missing_rate']==.5
 assert a['average_jaccard']==0 and np.isclose(b['average_jaccard'],.25)
 assert a['visibility_count']==3
