"""Selection invariants protect the query budget and material-point initialization."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from select_dino_queries import sample_points,kmeans

def test_small_cluster_survives_budget_and_no_duplicate_points():
 labels=np.array([0]*100+[1]*3+[2]);xy=np.c_[np.arange(104),np.arange(104)%7]
 selected,quota=sample_points(labels,xy,32,3)
 assert len(selected)==len(set(selected))==32
 assert quota[1]>=2 and quota[2]==1
 assert np.array_equal(np.bincount(labels[selected],minlength=3),quota)

def test_constant_features_and_budget_above_available():
 x=np.ones((20,8),np.float32);x/=np.linalg.norm(x,axis=1,keepdims=True)
 labels,centers=kmeans(x,12,0);assert np.isfinite(centers).all()
 indices,quota=sample_points(labels,np.c_[np.arange(20),np.zeros(20)],64,12)
 assert len(indices)==20 and len(set(indices))==20

def test_sampling_is_deterministic():
 rng=np.random.default_rng(4);x=rng.normal(size=(80,8)).astype(np.float32);x/=np.linalg.norm(x,axis=1,keepdims=True)
 a,c=kmeans(x,6,0);b,d=kmeans(x,6,0);assert np.array_equal(a,b);assert np.array_equal(c,d)
