import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from depth_interventions import resize_depth


def test_boundary_aware_does_not_create_surface_between_depth_layers():
    d=np.tile(np.array([1,1,9,9],np.float32),(2,1))
    bilinear=resize_depth(d,(3,2),'bilinear')
    preserved=resize_depth(d,(3,2),'boundary_aware')
    assert bilinear[0,1]==5
    assert np.isin(preserved,[1,9]).all()


def test_smooth_depth_retains_interpolation_and_missing_surface_is_not_filled():
    d=np.tile(np.array([1,1,1.02,1.02],np.float32),(2,1))
    np.testing.assert_allclose(resize_depth(d,(3,2),'boundary_aware'),resize_depth(d,(3,2),'bilinear'))
    d[:,2:]=0
    assert np.isin(resize_depth(d,(3,2),'boundary_aware'),[0,1]).all()
