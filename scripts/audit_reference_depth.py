"""Separate released depth/track disagreement from depth-resampling artifacts."""
import csv
import json
from pathlib import Path
import cv2
import numpy as np
from geometry_bridge import resize_matrix,transform_uv
from lift_cached_tracks import sample_depth
ROOT=Path(__file__).resolve().parents[1]


def nearest(depth,uv):
    finite=np.isfinite(uv).all(-1)
    xy=np.floor(np.where(finite[:,None],uv,0)+.5).astype(int)
    good=finite&(xy[:,0]>=0)&(xy[:,0]<depth.shape[1])&(xy[:,1]>=0)&(xy[:,1]<depth.shape[0])
    z=np.full(len(uv),np.nan);z[good]=depth[xy[good,1],xy[good,0]];z[z<=0]=np.nan
    return z


def main():
    doc=ROOT/'docs/experiments/2026-09-16';manifest=json.loads((doc/'lsfodyssey_manifest.json').read_text());rows=[]
    for rel in manifest['pilot']:
        source=ROOT/rel;depth=np.load(source/'deps.npz')['deps'][:,0].astype(np.float32);gt=np.load(source/'track.npz')['track_g']
        mask=(gt[...,3]>0)&(gt[...,4]>0)&(gt[...,2]>0);mask[0]=False
        a=resize_matrix([depth.shape[2],depth.shape[1]],[512,288]);samples={k:[] for k in ['native_nearest','native_bilinear','512_nearest_exact_bilinear_query','512_bilinear_bilinear_query']}
        for t,d in enumerate(depth):
            uv=gt[t,:,:2];small_uv=transform_uv(uv,a)
            samples['native_nearest'].append(nearest(d,uv));samples['native_bilinear'].append(sample_depth(d,uv)[0])
            for method,interp in [('512_nearest_exact_bilinear_query',cv2.INTER_NEAREST_EXACT),('512_bilinear_bilinear_query',cv2.INTER_LINEAR)]:
                samples[method].append(sample_depth(cv2.resize(d,(512,288),interpolation=interp),small_uv)[0])
        for method,values in samples.items():
            z=np.stack(values);absolute=np.abs(z-gt[...,2]);relative=absolute/gt[...,2]
            rows.append(dict(sequence=rel,method=method,count=int(mask.sum()),finite_fraction=float(np.isfinite(z)[mask].mean()),
              absolute_mean=float(np.nanmean(absolute[mask])),absolute_median=float(np.nanmedian(absolute[mask])),
              relative_p90=float(np.nanquantile(relative[mask],.9)),relative_p99=float(np.nanquantile(relative[mask],.99)),
              within_5pct=float((relative[mask]<=.05).mean()),within_10pct=float((relative[mask]<=.1).mean())))
        print(rel,{r['method']:round(r['within_5pct'],3) for r in rows[-4:]},flush=True)
    (doc/'reference_depth_audit.json').write_text(json.dumps(dict(scope='GT-visible and valid, post-query frames, frozen 20-clip pilot; no model inference. Resampling comparison is diagnostic only and does not change the current inference protocol.',rows=rows),indent=2))
    with (doc/'reference_depth_audit.csv').open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)


if __name__=='__main__':main()
