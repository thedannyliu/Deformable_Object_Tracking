"""DOT C01 reference-geometry diagnostic, with fixed material-coordinate binding.

Depth/masks are rasterized from released UV-derived meshes (privileged inputs).
No future point IDs or correspondences are passed to the tracker.
"""
import argparse
import io
import json
from pathlib import Path
import sys
import time
import zipfile
import cv2
import numpy as np

ROOT=Path(__file__).resolve().parents[2]


def rasterize(vertices, faces, k, wh):
    w,h=wh;depth=np.full((h,w),np.inf,np.float64)
    pix=vertices@k.T;uv=pix[:,:2]/pix[:,2:]
    for face in faces:
        tri=uv[face];z=vertices[face,2]
        if (z<=0).any():continue
        lo=np.maximum(np.floor(tri.min(0)).astype(int),[0,0]);hi=np.minimum(np.ceil(tri.max(0)).astype(int),[w-1,h-1])
        if (hi<lo).any():continue
        x,y=np.meshgrid(np.arange(lo[0],hi[0]+1),np.arange(lo[1],hi[1]+1))
        p0,p1,p2=tri;den=(p1[1]-p2[1])*(p0[0]-p2[0])+(p2[0]-p1[0])*(p0[1]-p2[1])
        if abs(den)<1e-10:continue
        a=((p1[1]-p2[1])*(x-p2[0])+(p2[0]-p1[0])*(y-p2[1]))/den
        b=((p2[1]-p0[1])*(x-p2[0])+(p0[0]-p2[0])*(y-p2[1]))/den;c=1-a-b
        inside=(a>=-1e-7)&(b>=-1e-7)&(c>=-1e-7)
        candidate=1/np.maximum(a/z[0]+b/z[1]+c/z[2],1e-10)
        patch=depth[lo[1]:hi[1]+1,lo[0]:hi[0]+1]
        np.minimum(patch,np.where(inside,candidate,np.inf),out=patch)
    depth[~np.isfinite(depth)]=0
    return depth.astype(np.float32)


def read_ply(blob):
    lines=[s.strip() for s in blob.decode().splitlines() if s.strip()];end=lines.index('end_header')
    nv=int(next(s for s in lines if s.startswith('element vertex ')).split()[-1])
    nf=int(next(s for s in lines if s.startswith('element face ')).split()[-1])
    vertices=np.loadtxt(io.StringIO('\n'.join(lines[end+1:end+1+nv])))[:,:3]
    face_rows=[list(map(int,s.split())) for s in lines[end+1+nv:end+1+nv+nf]]
    assert all(r[0]==3 for r in face_rows)
    return vertices,np.array([r[1:] for r in face_rows])


def main():
    p=argparse.ArgumentParser();p.add_argument('--frames',type=int,default=120);p.add_argument('--scene',choices=['C01'],default='C01');a=p.parse_args()
    sys.path.insert(0,str(ROOT/'external/trackDeform3D'))
    from tracker.fabric_tracker import FabricTrackerFull
    import trimesh
    from tracking_benchmark.core.geometry_bridge import resize_matrix,project
    from tracking_benchmark.core.lift_cached_tracks import sha
    out=ROOT/'results/3d_audit/dot'/a.scene;out.mkdir(parents=True,exist_ok=True)
    assert not (out/'audit.json').exists(),'Use a fresh output; do not overwrite a completed diagnostic'
    archive=ROOT/'data/DOT/C01-10.zip';z=zipfile.ZipFile(archive);scene=a.scene
    cal=next(s for s in z.read(scene+'/cam_info/calib_info.txt').decode().splitlines() if s.startswith('cam001:'))
    values=np.array(list(map(float,cal.split(':')[1].split())))
    assert np.allclose(values[10:14],[1,0,0,0]) and np.allclose(values[14:17],0), 'C01 camera 1 must be the world frame'
    k=np.array([[values[0],values[4],values[1]],[0,values[0]*values[3],values[2]],[0,0,1.]])
    source_wh=list(map(int,values[-2:]));wh=[612,512];ks=resize_matrix(source_wh,wh)@k
    depths=[];rgbs=[];vertices=[];errors=[];faces=None
    for t in range(1,a.frames+1):
        v,f=read_ply(z.read(f'{scene}/template/frame{t:06d}_cam001.ply'))
        if faces is None:faces=f
        else:np.testing.assert_array_equal(faces,f)
        gt3=np.loadtxt(io.BytesIO(z.read(f'{scene}/coordinates/3d/frame{t:06d}_cam001.txt')),delimiter=',')
        # C01 coordinate TXT values are exactly half the released PLY vertices.
        # Validate that fixed release conversion; track/evaluate in PLY units.
        np.testing.assert_allclose(v,2*gt3,atol=1e-5,rtol=0)
        gt2=np.loadtxt(io.BytesIO(z.read(f'{scene}/coordinates/2d/frame{t:06d}_cam001.txt')),delimiter=',')
        uv=v@k.T;uv=uv[:,:2]/uv[:,2:];errors.append(np.linalg.norm(uv-gt2,axis=-1))
        frame=cv2.imdecode(np.frombuffer(z.read(f'{scene}/images/normal_view/frame{t:06d}_cam001.jpg'),np.uint8),cv2.IMREAD_COLOR)
        assert list(frame.shape[1::-1])==source_wh
        rgbs.append(cv2.resize(frame,wh));depths.append(rasterize(v,faces,ks,wh));vertices.append(v)
    vertices=np.stack(vertices);depths=np.stack(depths);rgbs=np.stack(rgbs);errors=np.stack(errors)
    assert np.quantile(errors,.99)<2.,'Calibration gate failed'
    np.savez_compressed(out/'reference_geometry.npz',depths=depths,intrinsics=np.repeat(ks[None],a.frames,axis=0),extrinsics=np.repeat(np.eye(4)[None],a.frames,axis=0),masks=depths>0)
    tracker=FabricTrackerFull(intrinsics=ks,max_depth=2000.,n_outer_iterations=20,n_edge_iterations=15,edge_weight=.5,edge_tolerance=.02,repulsion_iterations=500,repulsion_lr=5.,ee_poses_3d=None)
    history=[];timings=[];modes=[]
    for t,d in enumerate(depths):
        start=time.perf_counter();r=tracker.process_frame(d,d>0,t);timings.append(time.perf_counter()-start)
        modes.append(r.get('mode'));kp=r.get('keypoints');history.append(kp if kp is not None else np.full((36,3),np.nan))
        if t==0:
            assert kp is not None and np.isfinite(kp).all(),'Initialization failed'
            mesh=trimesh.Trimesh(vertices=vertices[0],faces=faces,process=False)
            closest,dist,face_id=trimesh.proximity.closest_point_naive(mesh,kp)
            weights=trimesh.triangles.points_to_barycentric(vertices[0][faces[face_id]],closest)
            assert dist.max()<2.,'Initialization is too far from the reference surface'
            bound_faces=faces[face_id]
        if t%20==0:print('DOT frame',t,'mode',r.get('mode'),flush=True)
    pred=np.stack(history);gt=np.einsum('tnkc,nk->tnc',vertices[:,bound_faces],weights)
    # Fixed face IDs and barycentric weights: never rematch later predictions to the surface.
    epe=np.linalg.norm(pred-gt,axis=-1);valid=np.isfinite(pred).all(-1)
    uv,zz=project(pred,np.repeat(ks[None],a.frames,axis=0),np.repeat(np.eye(4)[None],a.frames,axis=0))
    guv,_=project(gt,np.repeat(ks[None],a.frames,axis=0),np.repeat(np.eye(4)[None],a.frames,axis=0))
    e2=np.linalg.norm((uv-guv)*[256/wh[0],256/wh[1]],axis=-1)
    np.savez_compressed(out/'tracks_and_reference.npz',coords_world=pred,gt_world=gt,tracks=uv,gt_uv=guv,bound_faces=bound_faces,barycentric=weights,vertices=vertices,faces=faces)
    video=cv2.VideoWriter(str(out/'material_reference_overlay.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),15,tuple(wh))
    for frame,pp,gg in zip(rgbs,uv,guv):
        frame=frame.copy()
        for px,gx in zip(pp,gg):
            if np.isfinite(gx).all():cv2.circle(frame,tuple(np.rint(gx).astype(int)),3,(0,255,0),1)
            if np.isfinite(px).all():cv2.circle(frame,tuple(np.rint(px).astype(int)),2,(0,0,255),-1)
        cv2.putText(frame,'GT green / prediction red | playback 15 FPS',(8,20),cv2.FONT_HERSHEY_SIMPLEX,.45,(255,255,255),1);video.write(frame)
    video.release()
    result=dict(scene=scene,source_frames=[1,a.frames],source_fps='not established; 15 FPS visualization only',
                setup='reference mesh rasterized depth and mask; normal RGB for visualization only; TrackDeform3D observation-only',
                reference='fixed first-frame triangle+barycentric material binding on released UV-derived mesh; not rematched over time',
                units='released PLY mesh units; no metric-unit claim pending release validation',coordinate_txt_to_mesh_scale=2.0,
                geometry_reprojection_median_px=float(np.median(errors)),geometry_reprojection_p99_px=float(np.quantile(errors,.99)),
                initialization_surface_distance_max=float(dist.max()),
                epe3d_mean=float(np.nanmean(epe[1:])),epe3d_median=float(np.nanmedian(epe[1:])),epe3d_p90=float(np.nanquantile(epe[1:],.9)),
                epe2d_256_mean=float(np.nanmean(e2[1:])),finite_fraction=float(valid[1:].mean()),core_seconds=sum(timings),
                core_fps=a.frames/sum(timings),frame_modes=modes,archive_sha256=sha(archive),
                caveats=['single diagnostic scene, not a benchmark ranking','depth/mask share the reference reconstruction; privileged geometry','material coordinates are interpolated on the reference mesh','all-node error; no visibility-stratified result yet'])
    (out/'audit.json').write_text(json.dumps(result,indent=2))
    (ROOT/'docs/experiments/2026-09-16/dot_C01_material_diagnostic.json').write_text(json.dumps(result,indent=2))
    print(json.dumps(result),flush=True)


if __name__=='__main__':main()
