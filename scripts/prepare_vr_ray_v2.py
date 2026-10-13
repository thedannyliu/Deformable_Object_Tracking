"""VR v2: fixed firstframe camera, continuous geometric visibility, visible queries."""
import argparse,hashlib,json
from pathlib import Path
import cv2,numpy as np,zarr
from event_diagnostics import ROOT,sha,read_json
from public_gt_data import raster,select_spread,save_clip
from public_gt_ray_visibility import exact_visibility,material_equivalence


def prepare(root,group,out,frozen_queries=None):
    if (out/'metadata.json').exists():return
    selection=read_json(root/'selection.json');names=selection['samples'][group];z=zarr.open(root/'extracted/vr_folding_dataset.zarr'/group.split('_')[1],mode='r');mesh=z['samples'][names[0]]['mesh'];v0=mesh['cloth_verts'][:];faces=mesh['cloth_faces_tri'][:];canonical=mesh['cloth_nocs_verts'][:];poses=np.array([z['samples'][n]['mesh/cloth_verts'][:] for n in names]);classes,representatives=material_equivalence(canonical,poses);representative_for_vertex=representatives[classes]
    center=(v0.min(0)+v0.max(0))/2;scale=max(np.ptp(v0[:,[0,2]],axis=0))*1.5;k=np.array([[220/scale,0,128],[0,220/scale,128],[0,0,1.]])
    def camera(v):return np.c_[v[:,0]-center[0],v[:,2]-center[2],1-(v[:,1]-center[1])]
    initial=camera(v0);project=initial@k.T;u0=project[:,:2]/project[:,2:]
    frozen=read_json(frozen_queries or ROOT/'data/public_gt_v1'/('vr_'+group)/'queries.json');ids=np.array([int(q['point_id']) for q in frozen])
    visible,known,_=exact_visibility(initial,faces,k,ids,[256,256],material_classes=classes)
    assert (visible&known).all(), 'Frozen original queries are not unambiguously visible';np.testing.assert_allclose(u0[ids],[[q['x'],q['y']] for q in frozen],atol=1e-5,rtol=0);rgb=[];uv=[];vis=[];kn=[];source_frames=[]
    for name in names:
        mesh=z['samples'][name]['mesh'];v=mesh['cloth_verts'][:];np.testing.assert_array_equal(mesh['cloth_faces_tri'][:],faces);np.testing.assert_allclose(mesh['cloth_nocs_verts'][:],canonical,atol=1e-6);vc=camera(v)
        np.testing.assert_allclose(v,v[representative_for_vertex],atol=1e-6,rtol=0)
        normal=np.cross(vc[faces[:,1]]-vc[faces[:,0]],vc[faces[:,2]]-vc[faces[:,0]]);normal/=np.maximum(np.linalg.norm(normal,axis=-1,keepdims=True),1e-9);light=.5+.5*np.abs(normal@np.array([.2,.3,.9327]));colors=(np.array([75,120,185])[None]*light[:,None]).astype(np.uint8)
        _,im,u=raster(vc,faces,k,[256,256],colors);a,b,_=exact_visibility(vc,faces,k,ids,[256,256],material_classes=classes);vv=np.zeros(len(v),bool);kk=np.zeros(len(v),bool);vv[ids]=a;kk[ids]=b;rgb.append(im);uv.append(u);vis.append(vv);kn.append(kk);source_frames.append(int(name.rsplit('_',1)[1]))
    assert np.array(vis)[0,ids].all() and np.array(kn)[0,ids].all()
    hashes={str(p.relative_to(root)):sha(p) for name in names for p in (root/'extracted/vr_folding_dataset.zarr'/group.split('_')[1]/'samples'/name/'mesh').rglob('*') if p.is_file()};sourcehash=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    meta=dict(dataset='VR-Folding-rendered-material-ray-v2',source_group=group,source_sha256=sourcehash,source_path=str(root),source_revision=selection['revision'],reference_kind='simulation fixed material mesh vertex; exact continuous ray visibility; no hands',visibility_kind='continuous ray/triangle, nonincident coplanar contact unknown',identity='canonical duplicate-vertex equivalence, full pose consistency validated; selected fixed vertex; two-sided thin-shell render',source_unit='distinct garment asset-motion',renderer=dict(camera='overhead perspective, firstframe bounds only',center=center.tolist(),intrinsics=k.tolist(),hands=False,texture='uniform color + fixed two-sided face-normal lighting',renderer_sha256=sha(__file__)))
    quality=dict(initial_query_ids_frozen_from_v1=True,material_equivalence_scope='reference-only same canonical and consistent full pose; no future coordinates enter inference or query refinement',frames=len(names),vertices=len(v0),faces=len(faces),constant_faces_and_nocs=True,initial_queries_exactly_visible=True,ray_tolerance_relative=1e-6,source_file_hashes=hashes,selected_geometric_visibility_known_fraction=float(np.array(kn)[:,ids].mean()),material_class_count=int(classes.max()+1),duplicate_vertex_count=len(classes)-len(representatives),data_version='material-ray-v2; separate from old pixel-proxy GT and query selection')
    save_clip(out,np.array(rgb),np.array(uv),np.array(vis),np.array(kn),ids,meta,source_frames,quality);print('VR RAY V2',group,len(names),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--source',type=Path,required=True);p.add_argument('--group',required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--frozen-queries',type=Path);a=p.parse_args();prepare(a.source,a.group,a.output,a.frozen_queries)
