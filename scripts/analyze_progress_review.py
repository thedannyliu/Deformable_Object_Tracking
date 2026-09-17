"""Frozen-result sensitivity and mu0-basis representation diagnostics; no training."""
import hashlib, importlib.util, json
from pathlib import Path
import numpy as np
import torch
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/experiments/2026-09-17-review'
BASIS=ROOT/'external/mu0/src/lerobot/datasets/bspline_basis.py'
spec=importlib.util.spec_from_file_location('official_basis',BASIS)
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)

def stats(x,gt,mask,diag):
    finite=np.isfinite(x).all(-1);e=np.linalg.norm(x-gt,axis=-1);e[~finite]=np.inf
    selected=e[mask&finite]
    return {'n':int(mask.sum()),'finite_fraction':float(finite[mask].mean()),'mean':float(selected.mean()) if len(selected) else None,'median':float(np.median(selected)) if len(selected) else None,'pck_2pct':float((e[mask]<.02*diag).mean()),'mean_pct_diagonal':float(100*selected.mean()/diag) if len(selected) else None}

def to_uvz(x,k,wh,diag):
    p=x@k.T
    return np.concatenate([p[...,:2]/p[...,2:3]/np.array(wh),x[...,2:3]/diag],axis=-1)

def to_xyz(p,k,wh,diag):
    z=p[...,2:3]*diag
    ray=np.concatenate([p[...,:2]*np.array(wh),np.ones_like(z)],axis=-1)@np.linalg.inv(k).T
    return ray*z

def fit(x,k,wh,diag,d):
    p=to_uvz(x,k,wh,diag);basis=module.build_bspline_basis(d,32,dtype=torch.float64).numpy()
    assert np.allclose(basis.sum(1),1)
    result=np.full_like(p,np.nan)
    for n in range(p.shape[1]):
        valid=np.isfinite(p[:,n]).all(-1)
        if not valid[0] or valid.sum()<d or np.linalg.matrix_rank(basis[valid])<d:continue
        delta=p[:,n]-p[0,n]
        ctrl=np.linalg.lstsq(basis[valid],delta[valid],rcond=None)[0]
        result[:,n]=basis@ctrl+p[0,n]
    return to_xyz(result,k,wh,diag)

def main():
    torch.set_num_threads(2)
    report=json.loads((ROOT/'results/common_metrics.json').read_text());clips=list(report['clips']);dclips=clips[:3];rclips=clips[3:]
    records=[]
    for m in report['methods']:
        if not all(c in m['per_clip'] for c in clips):continue
        d=np.array([m['per_clip'][c]['delta_avg'] for c in dclips]);r=np.array([m['per_clip'][c]['delta_avg'] for c in rclips]);gaps=[r.mean()-np.delete(d,i).mean() for i in range(3)]+[np.delete(r,i).mean()-d.mean() for i in range(3)]
        records.append({'method':m['id'],'deformable_delta':float(d.mean()),'rigid_delta':float(r.mean()),'gap_pp':float(100*(r.mean()-d.mean())),'without_wipe_deformable_delta':float(d[:2].mean()),'without_wipe_gap_pp':float(100*(r.mean()-d[:2].mean())),'leave_one_out_gap_range_pp':[100*min(gaps),100*max(gaps)],'per_clip_delta':dict(zip(clips,np.r_[d,r].tolist()))})
    ms={m['id']:m for m in report['methods']}
    interaction={}
    for m in ['alltracker','cotracker3_online','bootstapir']:
        interaction[m]={}
        for group,cc in [('deformable',dclips),('rigid',rclips)]:
            interaction[m][group]=100*float(np.mean([ms[m]['per_clip'][c]['delta_avg']-ms['vggt_tapip3d_continuous']['per_clip'][c]['delta_avg'] for c in cc]))
        interaction[m]['descriptive_difference_in_differences_pp']=interaction[m]['deformable']-interaction[m]['rigid']
    result={'scope':'Post hoc frozen-result diagnostic; no causal deformation or significance claim','source_sha256':hashlib.sha256((ROOT/'results/common_metrics.json').read_bytes()).hexdigest(),'group_sensitivity':records,'tracker_gain_vs_continuous':interaction}
    (OUT/'six_clip_sensitivity.json').write_text(json.dumps(result,indent=2))
    rows=[]
    for scene in ['C01','C05']:
        base=ROOT/'results/3d_audit_phase2/dot'/scene
        ref=np.load(base/'reference.npz');k=ref['intrinsics'];wh=json.loads((base/'prepared.json').read_text())['working_wh'];diag=float(np.linalg.norm(np.ptp(ref['gt_world'][0],axis=0)))
        for method in ['reference','official','tapip3d','alltracker','cotracker3_online']:
            xyz=ref['gt_world'] if method=='reference' else np.load(base/'stride1'/f'{method}_evaluated.npz')['coords_world']
            for d in ([4,7,10] if method=='reference' else [10]):
                raw=[];fitted=[];targets=[];masks=[];windows=[]
                for anchor in [0,32,64]:
                    sl=slice(anchor,anchor+33);fitxyz=fit(xyz[sl],k,wh,diag,d)
                    raw.append(xyz[sl][1:]);fitted.append(fitxyz[1:]);targets.append(ref['gt_world'][sl][1:]);masks.append(ref['visible'][sl][1:]);windows.append({'anchor':anchor,'raw':stats(raw[-1],targets[-1],masks[-1],diag),'fitted':stats(fitted[-1],targets[-1],masks[-1],diag)})
                a,b,g,v=map(np.concatenate,[raw,fitted,targets,masks]);paired=v&np.isfinite(a).all(-1)&np.isfinite(b).all(-1)
                rows.append({'scene':scene,'method':method,'n_ctrl':d,'horizon':32,'anchors':[0,32,64],'diagonal':diag,'raw_full':stats(a,g,v,diag),'fitted_full':stats(b,g,v,diag),'raw_paired':stats(a,g,paired,diag),'fitted_paired':stats(b,g,paired,diag),'paired_fraction':float(paired.sum()/v.sum()),'windows':windows})
    output={'protocol':'See PROTOCOL.md; official basis only, not full mu0 preprocessing','basis_sha256':hashlib.sha256(BASIS.read_bytes()).hexdigest(),'records':rows}
    (OUT/'spline_diagnostic.json').write_text(json.dumps(output,indent=2))
    for r in records[:5]: print(r['method'], 'gap',round(r['gap_pp'],2),'without wipe',round(r['without_wipe_gap_pp'],2),'LOO',r['leave_one_out_gap_range_pp'])
    for r in rows: print(r['scene'],r['method'],r['n_ctrl'],'raw',round(r['raw_paired']['mean'],4),'fit',round(r['fitted_paired']['mean'],4),'coverage',round(r['fitted_full']['finite_fraction'],3))
if __name__=='__main__':main()
