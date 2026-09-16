import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from run_lsfodyssey_pilot import metrics
from audit_dot_cloth import rasterize


def test_missing_predictions_remain_in_pck_denominator():
    gt2=np.zeros((2,2,2));gt3=np.zeros((2,2,3));uv=gt2.copy();xyz=gt3.copy()
    uv[1,1]=np.nan;xyz[1,1]=np.nan
    mask=np.array([[False,False],[True,True]])
    m=metrics(uv,xyz,gt2,gt3,mask,[256,256])
    assert m['delta_avg']==.5 and m['pck3d']['0.01']==.5
    assert m['finite_3d']==.5 and m['epe3d_dataset_units']['mean']==0


def test_zbuffer_uses_nearest_surface_and_preserves_empty_pixels():
    # Two triangles with identical projection but different depths.
    v=np.array([[0.,0,2],[4,0,2],[0,4,2],[0,0,4],[8,0,4],[0,8,4]])
    d=rasterize(v,np.array([[3,4,5],[0,1,2]]),np.eye(3),[4,4])
    assert d[0,0]==2 and d[1,1]==2 and d[3,3]==0
