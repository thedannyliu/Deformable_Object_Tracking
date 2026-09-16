"""Aggregation and coordinate checks independent of learned model accuracy."""
import sys
from pathlib import Path
import numpy as np
import torch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from compare_models import macro_average,SCALARS
from geometry_bridge import resize_matrix,transform_uv

def fixture(score,count):
    return {**{k:score for k in SCALARS},'position_count':count,
            'pck':{str(t):score for t in [1,2,4,8,16]},'jaccard':{str(t):score for t in [1,2,4,8,16]}}

def test_macro_weights_videos_not_annotations_and_requires_complete_pairs():
    per_clip={'short':fixture(.2,10),'long':fixture(.8,1000)}
    m=macro_average(per_clip,['short','long'])
    assert m['delta_avg']==.5 and m['pck']['8']==.5
    assert macro_average({'short':per_clip['short']},['short','long']) is None
    per_clip['short']['false_visible_rate']=None
    assert macro_average(per_clip,['short','long'])['false_visible_rate'] is None

def test_tap_raster_sampling_preserves_integer_pixel_centers():
    root=Path(__file__).resolve().parents[1]
    sys.path.insert(0,str(root/'external/tapnet'))
    from tapnet.torch.utils import map_coordinates_3d
    # A coordinate ramp gives an analytic answer at every subpixel location.
    t,y,x=np.meshgrid(np.arange(2),np.arange(8),np.arange(10),indexing='ij')
    feats=torch.tensor(np.stack([x,y,t],-1)[None],dtype=torch.float32)
    query=torch.tensor([[[1.,3.25+.5,6.75+.5]]])
    value=map_coordinates_3d(feats,query)
    assert torch.allclose(value,torch.tensor([[[6.75,3.25,1.]]]),atol=1e-5)
    source=np.array([[532.1428,451.4286]])
    native_raster=(source+.5)*[256/960,256/540]
    restored=native_raster*[960/256,540/256]-.5
    assert np.allclose(restored,source)

def test_dense_subpixel_query_and_flow_coordinate_conversion():
    import torch.nn.functional as F
    w,h=16,8;original=[960,540]
    a=resize_matrix(original,[w,h]);q=np.array([[532.1428,251.4286]])
    native=transform_uv(q,a)
    y,x=np.meshgrid(np.arange(h),np.arange(w),indexing='ij')
    # Affine flow interpolation must equal evaluating the field at the query.
    field=np.stack([2*x+3*y,4*x-y])[None].astype(np.float32)
    grid=torch.tensor((native/[w-1,h-1]*2-1)[None,:,None,:],dtype=torch.float32)
    sampled=F.grid_sample(torch.from_numpy(field),grid,align_corners=True)[0,:,0,0].numpy()
    expected=np.array([2*native[0,0]+3*native[0,1],4*native[0,0]-native[0,1]])
    assert np.allclose(sampled,expected,atol=1e-5)
    projected=transform_uv(native+sampled,np.linalg.inv(a))
    assert np.allclose(projected,q+expected*np.array(original)/[w,h],atol=1e-3)
