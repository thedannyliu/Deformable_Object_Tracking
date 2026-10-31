import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tracking_benchmark.core.query_timeline import common_query_start,restore_timeline,ranges_after_query
from tracking_benchmark.evaluation.metrics import evaluate

def test_nonzero_query_preserves_absolute_frame_mapping_and_scoring():
    T=393;q=np.array([[102,13.5,41.2],[102,25.3,40.1]])
    start=common_query_start(q,T);assert start==102
    local=np.stack([np.full((2,2),t,dtype=float) for t in range(T-start)])
    pred=restore_timeline(local,start,T)
    assert np.isnan(pred[:102]).all() and np.all(pred[102]==0) and np.all(pred[392]==290)
    pv=restore_timeline(np.ones((T-start,2),bool),start,T,False)
    assert not pv[:102].any() and pv[102:].all()
    gt=pred.copy();gt[:102]=0;gv=np.ones((T,2),bool);vl=np.zeros_like(gv);vl[[102,108,392]]=True
    m=evaluate(gt,gv,pred,pv,q[:,0],960,540,visibility_labeled=vl)
    assert m['position_count']==4 and m['delta_avg']==1 and m['missing_rate']==0

def test_progressive_ranges_keep_geometry_boundaries_and_complete_tail():
    chunks=[(s,min(s+32,393)) for s in range(0,393,32)]
    ranges=ranges_after_query(chunks,102,393)
    assert ranges[0]==(102,128) and ranges[-1]==(384,393)
    assert sum(e-s for s,e in ranges)==291
    assert ranges_after_query([(0,393)],102,393)==[(102,393)]
    assert ranges_after_query(chunks,0,393)==chunks

def test_inconsistent_query_frames_rejected_and_zero_start_unchanged():
    with pytest.raises(AssertionError):common_query_start([[0,1,2],[102,2,3]],393)
    a=np.zeros((5,2));assert restore_timeline(a,0,5) is a
