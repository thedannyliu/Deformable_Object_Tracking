"""Common metrics, material/surface error decomposition, and an identity metric control."""
import csv,json,subprocess,sys
from pathlib import Path
import numpy as np
import trimesh
from evaluate_dot_phase2 import score
from lift_cached_tracks import lift_sequence
from geometry_bridge import project
from compare_models import macro_average
ROOT=Path(__file__).resolve().parents[1];DOC=ROOT/'docs/experiments/2026-09-17-review';BASE=ROOT/'results/3d_audit_phase2/dot'
METHODS=['official','tapip3d','alltracker','cotracker3_online','cowtracker','spatracker_v2','spatracker_v2_validdepth','no_edge_force']

def main():
    records=[];decomp=[];controls=[]
    for scene in ['C01','C05']:
        root=BASE/scene;ref=np.load(root/'reference.npz');meta=json.loads((root/'prepared.json').read_text());depths=np.load(root/'depths.npy',mmap_mode='r');diag=float(np.linalg.norm(np.ptp(ref['gt_world'][0],axis=0)));edges=ref['edges'];rest=np.linalg.norm(ref['initial'][edges[:,0]]-ref['initial'][edges[:,1]],axis=-1)
        normals=np.cross(ref['vertices'][:,ref['bound_faces'][:,1]]-ref['vertices'][:,ref['bound_faces'][:,0]],ref['vertices'][:,ref['bound_faces'][:,2]]-ref['vertices'][:,ref['bound_faces'][:,0]])
        normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
        for stride in [1,2,3,6]:
            ids=np.arange(0,120,stride);gt=ref['gt_world'][ids];uvgt=ref['gt_uv'][ids];v=ref['visible'][ids].copy();v[0]=False;k=np.repeat(ref['intrinsics'][None],len(ids),0);ext=np.repeat(np.eye(4)[None],len(ids),0)
            for method in METHODS:
                path=root/f'stride{stride}'/method/'predictions.npz'
                if not path.exists() or not (path.parent/'run.json').exists():continue
                pred=np.load(path);uv=pred['tracks'];run=json.loads((path.parent/'run.json').read_text())
                if method in ['alltracker','cotracker3_online','cowtracker']:xyz,*_=lift_sequence(uv,depths[ids],k,ext,meta['working_wh'])
                else:xyz=pred['coords_world']*(meta['neural_depth_scale'] if method in ['tapip3d','spatracker_v2','spatracker_v2_validdepth'] else 1)
                assert xyz.shape==gt.shape
                common=v&((ids%6)==0)[:,None];length=np.linalg.norm(xyz[:,edges[:,0]]-xyz[:,edges[:,1]],axis=-1);gtlength=np.linalg.norm(gt[:,edges[:,0]]-gt[:,edges[:,1]],axis=-1);ev=v[:,edges[:,0]]&v[:,edges[:,1]];ef=ev&np.isfinite(length)
                metrics={name:score(xyz,uv,gt,uvgt,mask,diag,meta['working_wh']) for name,mask in [('visible',v),('common_visible',common)]}
                if 'native_tracks' in pred:
                    metrics['native_2d_with_same_xyz_mask']=score(xyz,pred['native_tracks'],gt,uvgt,v,diag,meta['working_wh'])
                    lifted,*_=lift_sequence(pred['native_tracks'],depths[ids],k,ext,meta['working_wh'])
                    metrics['native_2d_lifted']=score(lifted,pred['native_tracks'],gt,uvgt,v,diag,meta['working_wh'])
                    metrics['input_audit']=dict(first_frame_xyz_query_error=float(np.linalg.norm(xyz[0]-ref['initial'],axis=-1).mean()),first_frame_native_uv_query_error=float(np.linalg.norm(pred['native_tracks'][0]-pred['queries'][:,1:],axis=-1).mean()),camera_identity_max_abs=float(np.max(np.abs(pred['pred_camera']-np.eye(4)))),intrinsic_agreement_max_abs=float(np.max(np.abs(pred['pred_intrinsics']-np.load(path.parent.parent/'clip/geometry.npz')['intrinsics']))))
                seconds=run.get('core_forward_seconds',run.get('core_seconds',run.get('seconds')))
                record=dict(scene=scene,stride=stride,method=method,results=metrics,edge_rest_rmse=float(np.sqrt(np.mean((length-rest)[ef]**2))),edge_gt_rmse=float(np.sqrt(np.mean((length-gtlength)[ef]**2))),edge_coverage=float(ef.sum()/ev.sum()),core_seconds=seconds,processing_fps=len(ids)/seconds if seconds else None,gpu=run.get('gpu','CPU'),timing_scope=run.get('core_timing_scope',run.get('timing_scope','synchronized GPU forward only' if method=='tapip3d' else 'CPU tracking, initialization included')),source_run=str(path.parent.relative_to(ROOT)))
                records.append(record)
                if stride!=1:continue
                err=xyz-gt;normal=np.sum(err*normals,axis=-1);tangent=err-normal[...,None]*normals;finite=v&np.isfinite(xyz).all(-1);total=float(np.sum(err[finite]**2));surface=[]
                for t in range(1,len(ids)):
                    good=finite[t]
                    if not good.any():continue
                    mesh=trimesh.Trimesh(vertices=ref['vertices'][t],faces=ref['faces'],process=False)
                    _,distance,_=trimesh.proximity.closest_point_naive(mesh,xyz[t,good]);surface.extend(distance.tolist())
                decomp.append(dict(scene=scene,method=method,count=int(finite.sum()),coverage=float(finite.sum()/v.sum()),material_epe=float(np.linalg.norm(err[finite],axis=-1).mean()),normal_rms=float(np.sqrt(np.mean(normal[finite]**2))),tangent_rms=float(np.sqrt(np.mean(np.sum(tangent[finite]**2,axis=-1)))),tangent_squared_energy_fraction=float(np.sum(tangent[finite]**2)/total),nearest_mesh_distance_mean=float(np.mean(surface))))
                np.savez_compressed(root/'stride1'/f'{method}_review_evaluated.npz',coords_world=xyz,tracks=uv,source_indices=ids)
            if stride==1:
                wrong=gt[:,::-1].copy();wrong[0]=gt[0];e=np.linalg.norm(wrong-gt,axis=-1)
                controls.append(dict(scene=scene,permutation='reverse 36 material IDs after frame zero',unchanged_point_set=True,point_set_chamfer_to_gt=0.,material_epe=float(e[v].mean()),relative_pck_2pct=float((e[v]<.02*diag).mean()),scope='evaluator metric control, not inference'))
    (DOC/'extended_dot_results.json').write_text(json.dumps(records,indent=2));(DOC/'surface_identity_diagnostic.json').write_text(json.dumps(dict(decomposition=decomp,identity_control=controls),indent=2))
    for r in decomp:print(r,flush=True)
    report=json.loads((ROOT/'results/common_metrics.json').read_text());scores={}
    for clip,spec in report['clips'].items():
        run=ROOT/f'results/review_20260917/{clip}/cowtracker'
        if not (run/'run.json').exists():continue
        dest=run/'reference_metrics.json'
        subprocess.run([sys.executable,str(ROOT/'scripts/score_reference.py'),'--reference',str(ROOT/spec['reference']),'--run',str(run),'--output',str(dest)],check=True,stdout=subprocess.DEVNULL)
        result=json.loads(dest.read_text());old=next(m for m in report['methods'] if m['id']=='alltracker')['per_clip'][clip]
        for key in ['position_count','visibility_count','joint_count']:assert result[key]==old[key]
        scores[clip]=result
    result=dict(id='cowtracker',per_clip=scores,group_macro={g:macro_average({c:scores[c] for c in cc if c in scores},cc) for g,cc in report['groups'].items()},macro=macro_average(scores,report['clips']),complete=len(scores)==6)
    (DOC/'cowtracker_six_clip.json').write_text(json.dumps(result,indent=2));print(result['group_macro'])
if __name__=='__main__':main()
