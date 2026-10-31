"""Public material GT adapters; release metadata and renderer references are explicit."""
import argparse,io,json,pickle,re,time,zipfile,hashlib
from pathlib import Path
import cv2,numpy as np
from tracking_benchmark.core.event_diagnostics import ROOT,sha,write_json,read_json
from tracking_benchmark.data.audit_dot_cloth import read_ply

PROTOCOL='public-material-gt-v1'

def trial_group(name):
    # Conservative: all camera views and repeated exports of a numbered trial group.
    if name.startswith('gear_v2_'):return re.match(r'gear_v2_\d+',name)[0]
    return re.split(r'-(?:robot\d|basket|wrist|sawyer)|-pixels',name)[0]

def material_pattern_parameters(seed=0):
    rng=np.random.default_rng(seed);direction=rng.normal(size=(6,3));direction/=np.linalg.norm(direction,axis=1,keepdims=True)
    return direction*rng.uniform(4,12,size=(6,1)),rng.uniform(0,2*np.pi,size=(6,3))


def sample_material_pattern(coordinates,parameters):
    frequencies,phase=parameters
    return np.sin(2*np.pi*(np.asarray(coordinates)@frequencies.T)[...,None]+phase).mean(-2)


def raster(v,faces,k,wh,colors=None,material_coordinates=None,texture_amplitude=0,texture_seed=0,texture_lighting=None):
    w,h=wh;depth=np.full((h,w),np.inf,np.float32);rgb=np.full((h,w,3),[42,45,48],np.uint8)
    uv=v@k.T;uv=uv[:,:2]/uv[:,2:];pattern=material_pattern_parameters(texture_seed) if texture_amplitude else None
    if texture_amplitude and (material_coordinates is None or colors is None):raise ValueError('Texture requires canonical coordinates and unchanged base colors')
    for i,face in enumerate(faces):
        tri=uv[face];z=v[face,2]
        if (z<=0).any() or not np.isfinite(tri).all():continue
        lo=np.maximum(np.floor(tri.min(0)).astype(int),[0,0]);hi=np.minimum(np.ceil(tri.max(0)).astype(int),[w-1,h-1])
        if (hi<lo).any():continue
        p0,p1,p2=tri;den=(p1[0]-p0[0])*(p2[1]-p0[1])-(p1[1]-p0[1])*(p2[0]-p0[0])
        if abs(den)<1e-10:continue
        x,y=np.meshgrid(np.arange(lo[0],hi[0]+1),np.arange(lo[1],hi[1]+1))
        a=((p1[1]-p2[1])*(x-p2[0])+(p2[0]-p1[0])*(y-p2[1]))/den
        b=((p2[1]-p0[1])*(x-p2[0])+(p0[0]-p2[0])*(y-p2[1]))/den;c=1-a-b
        inv=a/z[0]+b/z[1]+c/z[2];candidate=1/np.maximum(inv,1e-8)
        patch=depth[lo[1]:hi[1]+1,lo[0]:hi[0]+1];mask=(a>=-1e-6)&(b>=-1e-6)&(c>=-1e-6)&(candidate<patch)
        patch[mask]=candidate[mask]
        if colors is not None:
            color=colors[i]
            if texture_amplitude and mask.any():
                # Perspective-correct interpolation of material coordinates. No point/query IDs.
                weights=np.stack([a/z[0],b/z[1],c/z[2]],-1)[mask]/np.maximum(inv[mask,None],1e-8)
                coordinates=weights@material_coordinates[face]
                lighting=1 if texture_lighting is None else texture_lighting[i]
                color=np.clip(colors[i]+texture_amplitude*lighting*sample_material_pattern(coordinates,pattern),0,255).astype(np.uint8)
            rgb[lo[1]:hi[1]+1,lo[0]:hi[0]+1][mask]=color
    return depth,rgb,uv

def geometry_visibility(v,uv,depth,diag):
    h,w=depth.shape;inside=np.isfinite(uv).all(-1)&(uv[:,0]>=0)&(uv[:,0]<w)&(uv[:,1]>=0)&(uv[:,1]<h)&(v[:,2]>0)
    p=np.rint(np.nan_to_num(uv)).astype(int);p=np.clip(p,[0,0],[w-1,h-1]);near=cv2.dilate(np.where(np.isfinite(depth),-depth,-1e9),np.ones((3,3),np.uint8));z=-near[p[:,1],p[:,0]]
    gap=v[:,2]-z;vis=inside & (gap<=diag*.002);known=(~inside)|(gap>=diag*.01)|vis
    # No rendered support near a surface boundary: exclude ambiguous boundary instead of false hidden.
    known[inside & (z>=1e8)]=False
    return vis,known,gap

def select_spread(uv,visible,n=8):
    ids=np.flatnonzero(visible & np.isfinite(uv).all(-1))
    if not len(ids):raise ValueError('No visible frame-zero GT points')
    chosen=[int(ids[0])]
    while len(chosen)<min(n,len(ids)):
        ds=np.linalg.norm(uv[ids,None]-uv[chosen],axis=-1).min(-1);ds[np.isin(ids,chosen)]=-1
        chosen.append(int(ids[ds.argmax()]))
    return np.array(chosen)

def save_clip(out,rgb,uv,visible,known,ids,meta,source_frames,quality):
    if (out/'metadata.json').exists():return
    out.mkdir(parents=True,exist_ok=True);T,H,W,_=rgb.shape
    meta.update(clip_id=out.name,protocol_id=PROTOCOL,frames=T,working_wh=[W,H],source_frame_ids=list(map(int,source_frames)),fps=15,fps_interpretation='visualization playback only; capture FPS not asserted',point_ids=[str(int(i)) for i in ids])
    np.save(out/'rgb.npy',rgb);np.savez_compressed(out/'gt.npz',tracks=uv[:,ids],visible=visible[:,ids],visibility_labeled=known[:,ids],position_labeled=np.isfinite(uv[:,ids]).all(-1),point_ids=np.array(meta['point_ids']))
    qs=[dict(clip_id=out.name,protocol_id=PROTOCOL,source_sha256=meta['source_sha256'],point_id=str(int(j)),frame_id=0,x=float(uv[0,j,0]),y=float(uv[0,j,1])) for j in ids]
    for q in qs:assert 0<=q['x']<W and 0<=q['y']<H
    write_json(out/'queries.json',qs);quality.update(initial_query_max_error256=0.,rgb_sha256=sha(out/'rgb.npy'),gt_sha256=sha(out/'gt.npz'),query_sha256=sha(out/'queries.json'),adapter_sha256=sha(__file__))
    write_json(out/'quality.json',quality);write_json(out/'metadata.json',meta)

def prepare_dot(archive,scene,out,max_frames=None):
    z=zipfile.ZipFile(archive);fs=sorted(x for x in z.namelist() if x.startswith(scene+'/images/normal_view/') and x.endswith('cam001.jpg'))
    if max_frames:fs=fs[:max_frames]
    values=np.array(list(map(float,next(x for x in z.read(scene+'/cam_info/calib_info.txt').decode().splitlines() if x.startswith('cam001:')).split(':')[1].split())))
    assert np.allclose(values[10:14],[1,0,0,0]) and np.allclose(values[14:17],0)
    k=np.array([[values[0],values[4],values[1]],[0,values[0]*values[3],values[2]],[0,0,1.]])
    srcwh=values[-2:].astype(int);w=min(512,srcwh[0]);h=round(srcwh[1]*w/srcwh[0]);wh=[w,h]
    # Exact pixel-center resize transforms; source projection converted by same matrix.
    a=np.array([[w/srcwh[0],0,(w/srcwh[0]-1)/2],[0,h/srcwh[1],(h/srcwh[1]-1)/2],[0,0,1.]])
    ks=a@k;rgb=[];uv=[];vis=[];known=[];frames=[];errors=[];faces=None
    for path in fs:
        t=int(re.search(r'frame(\d+)',path)[1]);v,f=read_ply(z.read(f'{scene}/template/frame{t:06d}_cam001.ply'))
        if faces is None:faces=f.copy();nv=len(v);diag=np.linalg.norm(np.ptp(v,axis=0))
        else:np.testing.assert_array_equal(faces,f);assert len(v)==nv
        depth,_,u=raster(v,faces,ks,wh);vv,kk,gap=geometry_visibility(v,u,depth,diag)
        txt=np.loadtxt(io.BytesIO(z.read(f'{scene}/coordinates/2d/frame{t:06d}_cam001.txt')),delimiter=',');pr=v@k.T;pr=pr[:,:2]/pr[:,2:];errors.extend(np.linalg.norm(pr-txt,axis=-1))
        im=cv2.imdecode(np.frombuffer(z.read(path),np.uint8),cv2.IMREAD_COLOR);assert list(im.shape[1::-1])==srcwh.tolist()
        rgb.append(cv2.cvtColor(cv2.resize(im,wh),cv2.COLOR_BGR2RGB));uv.append(u);vis.append(vv);known.append(kk);frames.append(t)
    uv=np.array(uv);vis=np.array(vis);known=np.array(known);ids=select_spread(uv[0],vis[0]&known[0]);group=scene
    meta=dict(dataset='DOT',source_group=group,source_sha256=sha(archive),source_path=str(archive),source_wh=srcwh.tolist(),reference_kind='released reconstructed mesh vertex projection; geometric visibility proxy; external occlusion not certified',visibility_kind='mesh self-occlusion with ambiguous depth band',identity='released fixed mesh vertex',source_unit='motion sequence; garment independence unknown',camera=1)
    quality=dict(frames=len(fs),vertices=nv,faces=len(faces),faces_constant=True,unmodified_txt_reprojection_p50_p99=np.quantile(np.array(errors)[np.isfinite(errors)],[.5,.99]).tolist(),txt_nonfinite_residual_count=int((~np.isfinite(errors)).sum()),txt_used_as_gt=False,visibility_tolerance_native_units=diag*.002,ambiguous_band_end_native_units=diag*.01,resize_matrix=a.tolist(),intrinsics=ks.tolist(),all_vertices_geometric_visible_fraction=float(vis.mean()),known_fraction=float(known.mean()))
    save_clip(out,np.array(rgb),uv,vis,known,ids,meta,frames,quality)

def prepare_robotap(pickle_path,names,outroot):
    with open(pickle_path,'rb') as f:d=pickle.load(f)
    source=sha(pickle_path)
    for name in names:
        out=outroot/('robotap_'+name)
        if (out/'metadata.json').exists():continue
        x=d[name];rgb=np.array(x['video']);T,H,W,_=rgb.shape;uv=np.array(x['points']).transpose(1,0,2)*[W,H];vis=~np.array(x['occluded']).T
        ids=np.flatnonzero(vis[0]&np.isfinite(uv[0]).all(-1)&(uv[0,:,0]>=0)&(uv[0,:,0]<W)&(uv[0,:,1]>=0)&(uv[0,:,1]<H))[:8]
        if not len(ids):raise ValueError('No frame-zero queries: '+name)
        meta=dict(dataset='RoboTAP',source_group=trial_group(name),original_clip=name,source_sha256=source,source_path=str(pickle_path),reference_kind='released human-assisted 2D trajectories',visibility_kind='released occlusion labels',identity='released track point ID',source_unit='conservative trial group; object roles unknown',query_selection='first8 annotation IDs visible at frame0; custom subset, joint query inference')
        save_clip(out,rgb,uv,vis,np.ones_like(vis),ids,meta,np.arange(T),dict(frames=T,total_point_ids=uv.shape[1],selected_point_ids=ids.tolist(),initial_gt_source='same released trajectory at frame0'))
        print('PREPARED',out.name,T,flush=True)


def prepare_vr(root,out,group=None):
    import zarr

    if group is None:
        z=zarr.open(root/'VR_Folding/vr_simulation_folding_dataset_example.zarr/Tshirt',mode='r');names=sorted(z['samples'].keys());source=read_json(root/'source.json');source_group='00068_Tshirt_000000'
    else:
        selection=read_json(root/'selection.json');source=dict(revision=selection['revision']);source_group=group
        z=zarr.open(root/'extracted/vr_folding_dataset.zarr'/group.split('_')[1],mode='r');names=selection['samples'][group]
    first=z['samples'][names[0]]['mesh'];faces=first['cloth_faces_tri'][:];canonical=first['cloth_nocs_verts'][:];v0=first['cloth_verts'][:]
    center=(v0.min(0)+v0.max(0))/2;scale=max(np.ptp(v0[:,[0,2]],axis=0))*1.5
    # Perspective overhead render using first-frame camera bounds, fixed later.
    k=np.array([[220/scale,0,128],[0,220/scale,128],[0,0,1.]])
    def camera(v):return np.c_[v[:,0]-center[0],v[:,2]-center[2],1-(v[:,1]-center[1])]
    rgb=[];uv=[];vis=[];known=[];diag=np.linalg.norm(np.ptp(camera(v0),axis=0));frames=[]
    for name in names:
        mesh=z['samples'][name]['mesh'];v=mesh['cloth_verts'][:];np.testing.assert_array_equal(mesh['cloth_faces_tri'][:],faces);np.testing.assert_allclose(mesh['cloth_nocs_verts'][:],canonical,atol=1e-6)
        vc=camera(v);normal=np.cross(vc[faces[:,1]]-vc[faces[:,0]],vc[faces[:,2]]-vc[faces[:,0]]);normal/=np.maximum(np.linalg.norm(normal,axis=-1,keepdims=True),1e-9);light=.5+.5*np.abs(normal@np.array([.2,.3,.9327]));colors=(np.array([75,120,185])[None]*light[:,None]).astype(np.uint8)
        depth,im,u=raster(vc,faces,k,[256,256],colors);vv,kk,_=geometry_visibility(vc,u,depth,diag);rgb.append(im);uv.append(u);vis.append(vv);known.append(kk);frames.append(int(name.rsplit('_',1)[1]))
    uv=np.array(uv);vis=np.array(vis);known=np.array(known);ids=select_spread(uv[0],vis[0]&known[0]);hashes={str(p.relative_to(root)):sha(p) for p in sorted(root.rglob('*')) if p.is_file() and (group is None or ('/samples/' in str(p) and p.parts[p.parts.index('samples')+1] in names))}
    sourcehash=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
    save_clip(out,np.array(rgb),uv,vis,known,ids,dict(dataset='VR-Folding-rendered',source_group=source_group,source_sha256=sourcehash,source_path=str(root),source_revision=source['revision'],reference_kind='simulation fixed material mesh vertex, new deterministic calibrated render',visibility_kind='renderer self-occlusion with ambiguous depth band',identity='fixed cloth vertex and NOCS validated',source_unit='one garment-motion, not independent multiple clips',renderer=dict(camera='overhead perspective, firstframe bounds only',center=center.tolist(),intrinsics=k.tolist(),hands=False,texture='uniform color + fixed two-sided face-normal lighting',renderer_sha256=sha(__file__))),frames,dict(frames=len(frames),vertices=len(v0),faces=len(faces),constant_faces_and_nocs=True,source_file_hashes=hashes))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--dataset',choices=['dot','robotap','vr'],required=True);p.add_argument('--source',type=Path);p.add_argument('--output',type=Path,required=True);p.add_argument('--scene');p.add_argument('--group');p.add_argument('--names',nargs='*');p.add_argument('--max-frames',type=int);a=p.parse_args()
    if a.dataset=='dot':prepare_dot(a.source,a.scene,a.output,a.max_frames)
    elif a.dataset=='robotap':prepare_robotap(a.source,a.names,a.output)
    else:prepare_vr(a.source,a.output,a.group)
