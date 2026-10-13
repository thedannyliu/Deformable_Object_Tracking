"""Paired appearance/update controls; preserve physical point and reference timelines."""
import argparse,hashlib,json
from pathlib import Path
import numpy as np
from event_diagnostics import ROOT,read_json,write_json,sha
from public_gt_data import raster

CONDITIONS={'uniform':(False,1),'texture':(True,1),'uniform_hold3':(False,3),'texture_hold3':(True,3)}


def held_indices(frames,repeats,last=True):
    return np.arange(frames)*repeats+(repeats-1 if last else 0)


def textured_rgb(clip,amplitude=64,seed=0):
    import zarr
    meta=read_json(clip/'metadata.json');source=Path(meta['source_path']);sel=read_json(source/'selection.json');g=meta['source_group'];names=sel['samples'][g]
    z=zarr.open(source/'extracted/vr_folding_dataset.zarr'/g.split('_')[1],mode='r');first=z['samples'][names[0]]['mesh'];canonical=first['cloth_nocs_verts'][:];faces=first['cloth_faces_tri'][:]
    material=(canonical-canonical.min(0))/max(float(np.ptp(canonical,axis=0).max()),1e-9)
    center=np.array(meta['renderer']['center']);k=np.array(meta['renderer']['intrinsics']);original=np.load(clip/'rgb.npy',mmap_mode='r');output=[]
    for t,name in enumerate(names):
        mesh=z['samples'][name]['mesh'];np.testing.assert_array_equal(mesh['cloth_faces_tri'][:],faces);np.testing.assert_allclose(mesh['cloth_nocs_verts'][:],canonical,atol=1e-6)
        v=mesh['cloth_verts'][:];vc=np.c_[v[:,0]-center[0],v[:,2]-center[2],1-(v[:,1]-center[1])]
        normal=np.cross(vc[faces[:,1]]-vc[faces[:,0]],vc[faces[:,2]]-vc[faces[:,0]]);normal/=np.maximum(np.linalg.norm(normal,axis=-1,keepdims=True),1e-9);light=.5+.5*np.abs(normal@np.array([.2,.3,.9327]));colors=(np.array([75,120,185])[None]*light[:,None]).astype(np.uint8)
        # Every original frame must replay byte-identically with zero texture amplitude.
        _,plain,_=raster(vc,faces,k,meta['working_wh'],colors)
        np.testing.assert_array_equal(plain,original[t])
        _,texture,_=raster(vc,faces,k,meta['working_wh'],colors,material_coordinates=material,texture_amplitude=amplitude,texture_seed=seed,texture_lighting=light)
        output.append(texture)
    return np.array(output)


def prepare(clip,outroot,amplitude=64,seed=0):
    meta=read_json(clip/'metadata.json');gt=np.load(clip/'gt.npz');qs=read_json(clip/'queries.json');assert all(q['frame_id']==0 for q in qs)
    original=np.load(clip/'rgb.npy',mmap_mode='r');cache=outroot/(f'texture_cache_{clip.name}_a{amplitude:g}_s{seed}.npy');outroot.mkdir(parents=True,exist_ok=True)
    if not cache.exists():np.save(cache,textured_rgb(clip,amplitude,seed))
    texture=np.load(cache,mmap_mode='r');assert texture.shape==original.shape;paths=[]
    for name,(textured,repeats) in CONDITIONS.items():
        out=outroot/(name+'_'+clip.name);paths.append(out)
        if (out/'metadata.json').exists():
            prior=read_json(out/'metadata.json');assert prior['render_treatment']['seed']==seed and prior['render_treatment']['amplitude']==(amplitude if textured else 0), 'Different treatment parameters require a new output root'
            continue
        out.mkdir(parents=True,exist_ok=True);rgb=texture if textured else original
        if repeats==1:(out/'rgb.npy').symlink_to((cache if textured else clip/'rgb.npy').resolve())
        else:np.save(out/'rgb.npy',np.repeat(rgb,repeats,axis=0))
        if repeats==1:(out/'gt.npz').symlink_to((clip/'gt.npz').resolve())
        else:np.savez_compressed(out/'gt.npz',**{k:np.repeat(gt[k],repeats,axis=0) if gt[k].ndim>=2 else gt[k] for k in gt.files})
        sourcehash=hashlib.sha256(json.dumps(dict(parent=meta['source_sha256'],rgb=sha(out/'rgb.npy'),condition=name,amplitude=amplitude,seed=seed),sort_keys=True).encode()).hexdigest()
        newmeta=dict(meta,clip_id=out.name,source_sha256=sourcehash,frames=len(rgb)*repeats,source_frame_ids=np.repeat(meta['source_frame_ids'],repeats).tolist(),control_kind=name,cue_condition=name,cue_parent=str(clip),repeat_count=repeats,reference_scope='same material IDs/GT; repeated rows are same physical observations, not extra independent labels',render_treatment=dict(amplitude=amplitude if textured else 0,seed=seed,material='procedural canonical field independent of query IDs',camera_motion_lighting_unchanged=True))
        queries=[dict(q,clip_id=out.name,source_sha256=sourcehash) for q in qs];write_json(out/'queries.json',queries)
        write_json(out/'quality.json',dict(parent_gt_sha256=sha(clip/'gt.npz'),gt_sha256=sha(out/'gt.npz'),rgb_sha256=sha(out/'rgb.npy'),query_sha256=sha(out/'queries.json'),reference_queries_numerically_unchanged=True,zero_texture_uniform_replay_all_frames_passed=True,source_last_indices=held_indices(len(original),repeats).tolist(),source_first_indices=held_indices(len(original),repeats,False).tolist(),adapter_sha256=sha(__file__)))
        write_json(out/'metadata.json',newmeta)
    return paths


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--clip',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--amplitude',type=float,default=64);p.add_argument('--seed',type=int,default=0);a=p.parse_args()
    for path in prepare(a.clip,a.output,a.amplitude,a.seed):print(path,flush=True)
