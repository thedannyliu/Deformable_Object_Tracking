"""Geometry, memory and causal proposal invariants; synthetic data only."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from material_relocalizer import sample,pixel_grid,topk_separated,MaterialRelocalizer


def test_feature_pixel_centers_roundtrip():
    f=np.eye(12,dtype=np.float32).reshape(3,4,12);wh=np.array([640,480]);xy=pixel_grid(f,wh)
    np.testing.assert_allclose(sample(f,xy,wh),f.reshape(12,12),atol=1e-6)


def test_separated_candidates_not_duplicate_peaks():
    xy=np.array([[1.,1],[2,1],[20,20],[40,40]]);ids=topk_separated(np.array([1,.99,.8,.7]),xy,np.array([256,256]),k=3)
    assert ids==[0,2,3]


def test_memory_retains_original_and_rejects_unverified_admissions():
    rng=np.random.default_rng(0);f=rng.normal(size=(4,4,16)).astype(np.float32);rgb=np.zeros((64,64,3),np.uint8);xy=np.array([32.,32.]);m=MaterialRelocalizer(f,rgb,xy,np.array([64,64]),'history',102)
    assert not m.maybe_update(f,rgb,xy,104,True,xy,False)
    assert not m.maybe_update(f,rgb,xy,104,False,xy,True)
    for t in range(104,200,8):m.maybe_update(f,rgb,xy,t,True,xy,True)
    assert len(m.memory)==9 and m.memory[0]['original'] and m.memory[0]['t']==102
    fixed=MaterialRelocalizer(f,rgb,xy,np.array([64,64]),'fixed',102)
    assert not fixed.maybe_update(f,rgb,xy,104,True,xy,True)


def test_no_future_frame_or_gt_is_required_for_proposals():
    rng=np.random.default_rng(0);f=rng.normal(size=(8,8,32)).astype(np.float32);f/=np.linalg.norm(f,axis=-1,keepdims=True)
    rgb=rng.integers(0,255,(128,128,3),dtype=np.uint8);xy=np.array([55.5,55.5]);m=MaterialRelocalizer(f,rgb,xy,np.array([128,128]),'fixed')
    point,accepted,candidates=m.propose(f,rgb)
    assert len(candidates)==5 and np.isfinite(point).all()
    assert len(m.memory)==1  # Searching alone must not write memory.


def test_degenerate_support_affine_cannot_pass_geometry_gate(monkeypatch):
    import cv2,json
    f=np.ones((8,8,16),np.float32)/4
    rgb=np.zeros((128,128,3),np.uint8)
    monkeypatch.setattr(cv2,'estimateAffine2D',lambda *a,**kw:(np.full((2,3),np.nan),np.ones((8,1),np.uint8)))
    m=MaterialRelocalizer(f,rgb,np.array([55.5,55.5]),np.array([128,128]),'support')
    _,accepted,candidates=m.propose(f,rgb)
    assert not accepted
    assert all(c['geometry_error'] is None and c['support_count']==0 for c in candidates)
    json.dumps(candidates,allow_nan=False)
