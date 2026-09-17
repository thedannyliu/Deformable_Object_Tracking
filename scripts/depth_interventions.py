"""Fixed, nonlearned depth resampling baselines; no trajectory reference is used."""
import cv2
import numpy as np


def resize_depth(depth, wh, mode):
    if mode=='bilinear':return cv2.resize(depth,wh,interpolation=cv2.INTER_LINEAR)
    nearest=cv2.resize(depth,wh,interpolation=cv2.INTER_NEAREST_EXACT)
    if mode=='nearest':return nearest
    assert mode=='boundary_aware'
    w,h=wh;H,W=depth.shape
    x=(np.arange(w)+.5)*W/w-.5;y=(np.arange(h)+.5)*H/h-.5
    x0=np.clip(np.floor(x).astype(int),0,W-1);x1=np.clip(x0+1,0,W-1)
    y0=np.clip(np.floor(y).astype(int),0,H-1);y1=np.clip(y0+1,0,H-1)
    values=np.stack([depth[yy[:,None],xx[None,:]] for yy in [y0,y1] for xx in [x0,x1]])
    lo=values.min(0);hi=values.max(0)
    boundary=(lo<=0)|(~np.isfinite(values).all(0))|((hi-lo)>0.05*np.maximum(lo,1e-8))
    return np.where(boundary,nearest,cv2.resize(depth,wh,interpolation=cv2.INTER_LINEAR)).astype(np.float32)
