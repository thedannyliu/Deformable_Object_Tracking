import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from evaluate_dot_phase2 import score


def test_material_pck_keeps_missing_predictions_as_failures():
    gt=np.zeros((1,2,3));uv=np.zeros((1,2,2));pred=gt.copy();pred[0,1]=np.nan
    result=score(pred,uv,gt,uv,np.ones((1,2),bool),2.,[256,256])
    assert result['finite_fraction']==.5
    assert result['relative_pck']['0.02']==.5
    assert result['epe_mean']==0.


def test_material_normalization_and_visibility_mask():
    gt=np.zeros((1,2,3));uv=np.zeros((1,2,2));pred=gt.copy();pred[0,0,0]=.1;pred[0,1,0]=100.
    result=score(pred,uv,gt,uv,np.array([[True,False]]),10.,[256,256])
    assert result['count']==1
    assert np.isclose(result['normalized_epe_mean'],.01)
    assert result['relative_pck']['0.02']==1.
