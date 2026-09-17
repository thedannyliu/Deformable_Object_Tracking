"""Independent material-coordinate scores; explicit missing-point coverage."""
import json
from pathlib import Path
import numpy as np
from geometry_bridge import project
from lift_cached_tracks import lift_sequence
ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/experiments/2026-09-16-phase2';BASE=ROOT/'results/3d_audit_phase2/dot'


def score(xyz,uv,gt,gtuv,mask,diag,wh):
    finite=np.isfinite(xyz).all(-1);e=np.linalg.norm(xyz-gt,axis=-1);e[~finite]=np.inf
    e2=np.linalg.norm((uv-gtuv)*[256/wh[0],256/wh[1]],axis=-1);e2[~np.isfinite(uv).all(-1)]=np.inf
    vals=e[mask&finite];n=int(mask.sum())
    if not n:return None
    return dict(count=n,finite_fraction=float(finite[mask].mean()),epe_mean=float(vals.mean()) if len(vals) else None,
        epe_median=float(np.median(vals)) if len(vals) else None,epe_p90=float(np.quantile(vals,.9)) if len(vals) else None,
        normalized_epe_mean=float(vals.mean()/diag) if len(vals) else None,
        epe2d_256_mean=float(np.mean(e2[mask&np.isfinite(e2)])) if (mask&np.isfinite(e2)).any() else None,
        relative_pck={str(t):float((e[mask]/diag<t).mean()) for t in [.01,.02,.05,.1]})


def main():
    records=[];scenes=json.loads((DOC/'dot_gate.json').read_text())['accepted']
    for scene in scenes:
        root=BASE/scene
        if not (root/'reference.npz').exists():continue
        ref=np.load(root/'reference.npz');meta=json.loads((root/'prepared.json').read_text());depths=np.load(root/'depths.npy',mmap_mode='r')
        diag=float(np.linalg.norm(np.ptp(ref['gt_world'][0],axis=0)))
        roles={'corners':[0,5,30,35], 'interior':[j for j in range(36) if 0<j//6<5 and 0<j%6<5]}
        roles['boundary_without_corners']=[j for j in range(36) if j not in roles['corners']+roles['interior']]
        for stride in [1,2,3,6]:
            out=root/f'stride{stride}';ids=np.arange(0,120,stride);gt=ref['gt_world'][ids];gtuv=ref['gt_uv'][ids];visible=ref['visible'][ids]
            if not out.exists():continue
            k=np.repeat(ref['intrinsics'][None],len(ids),0);e=np.repeat(np.eye(4)[None],len(ids),0)
            methods={'static':np.repeat(ref['initial'][None],len(ids),0)};uvs={}
            for method in ['official','no_corner_replacement','no_contour_erosion','no_contour_erosion_no_corner_replacement','tapip3d','alltracker','cotracker3_online']:
                path=out/method/'predictions.npz'
                if not path.exists() or not (path.parent/'run.json').exists():continue
                data=np.load(path)
                if method in ['alltracker','cotracker3_online']:
                    xyz,*_=lift_sequence(data['tracks'],depths[ids],k,e,meta['working_wh']);methods[method]=xyz;uvs[method]=data['tracks']
                else:
                    methods[method]=data['coords_world']*(meta['neural_depth_scale'] if method=='tapip3d' else 1.)
                    uvs[method]=data['tracks']
            methods['gt2d_lifted'],*_=lift_sequence(gtuv,depths[ids],k,e,meta['working_wh']);uvs['gt2d_lifted']=gtuv
            primary=['official','tapip3d','alltracker','cotracker3_online']
            shared=np.logical_and.reduce([np.isfinite(methods[m]).all(-1) for m in primary]) if all(m in methods for m in primary) else np.zeros_like(visible)
            for method,xyz in methods.items():
                uv=uvs.get(method)
                if uv is None:uv,_=project(xyz,k,e)
                post=np.ones(visible.shape,bool);post[0]=False
                common=post&((ids%6)==0)[:,None]
                masks={'all_nodes':post,'visible':post&visible,'hidden':post&~visible,'common_visible':common&visible,'common_all_nodes':common,
                    'first_update':post&(np.arange(len(ids))==1)[:,None], 'later_visible':post&visible&(ids>=10)[:,None],
                    'shared_finite_visible':post&visible&shared}
                for name,node_ids in roles.items():
                    nodes=np.zeros(36,bool);nodes[node_ids]=True;masks[name]=post&nodes[None];masks[name+'_visible']=post&visible&nodes[None]
                results={name:score(xyz,uv,gt,gtuv,m,diag,meta['working_wh']) for name,m in masks.items()}
                edges=ref['edges'];predlength=np.linalg.norm(xyz[:,edges[:,0]]-xyz[:,edges[:,1]],axis=-1);gtlength=np.linalg.norm(gt[:,edges[:,0]]-gt[:,edges[:,1]],axis=-1)
                edge_mask=visible[:,edges[:,0]]&visible[:,edges[:,1]];edge_mask[0]=False
                edge_err=(predlength-gtlength)[edge_mask];good=np.isfinite(edge_err)
                row=dict(scene=scene,stride=stride,method=method,source_indices=ids.tolist(),initial_graph_diagonal=diag,results=results,
                    shared_finite_visible_fraction=float((post&visible&shared).sum()/(post&visible).sum()),
                    edge_error_to_material_reference_rmse=float(np.sqrt(np.mean(edge_err[good]**2))) if good.any() else None,
                    finite_visible_edge_fraction=float(good.mean()) if len(good) else None,
                    per_frame_material_epe=[float(np.mean(v[np.isfinite(v)])) if np.isfinite(v).any() else None for v in np.linalg.norm(xyz-gt,axis=-1)])
                records.append(row)
                np.savez_compressed(out/f'{method}_evaluated.npz',coords_world=xyz,tracks=uv,source_indices=ids)
            (out/'metrics.json').write_text(json.dumps([r for r in records if r['scene']==scene and r['stride']==stride],indent=2))
    (DOC/'dot_results.json').write_text(json.dumps(records,indent=2));print('Scored',len(records),'scene/stride/method settings',flush=True)


if __name__=='__main__':main()
