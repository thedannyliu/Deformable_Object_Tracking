"""Prepare gated DOT material references and run official/corner-ablation strides."""
import argparse
import io
import json
import os
from pathlib import Path
import sys
import time
import zipfile
import cv2
import numpy as np
import trimesh
from audit_dot_cloth import read_ply,rasterize
from audit_dot_phase2 import camera
from geometry_bridge import resize_matrix,project
from lift_cached_tracks import sha
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'external/trackDeform3D'))
from tracker.fabric_tracker import FabricTrackerFull
BASE=ROOT/'results/3d_audit_phase2/dot'
DOC=ROOT/'docs/experiments/2026-09-16-phase2'


class NoCornerReplacement(FabricTrackerFull):
    """Suppress detection only inside track(); initialization/restarts remain official."""
    _suppress_corner_detection=False

    def _find_mask_corners(self,*args,**kwargs):
        return None if self._suppress_corner_detection else super()._find_mask_corners(*args,**kwargs)

    def track(self,*args,**kwargs):
        self._suppress_corner_detection=True
        try:return super().track(*args,**kwargs)
        finally:self._suppress_corner_detection=False


class NoTrackingContourErosion:
    """Keep official initialization; replace the contour's 9x9 erosion by identity only in tracking."""
    _inside_tracking=False

    def track(self,*args,**kwargs):
        self._inside_tracking=True
        try:return super().track(*args,**kwargs)
        finally:self._inside_tracking=False

    def _extract_contour_3d(self,*args,**kwargs):
        if not self._inside_tracking:return super()._extract_contour_3d(*args,**kwargs)
        # The official contour extractor has one erosion call. Scoped override preserves
        # every other operation; runs are single-threaded at the Python tracker level.
        original=cv2.erode
        def identity_kernel(src,kernel,*a,**kw):
            assert kernel.shape==(9,9),'Upstream contour erosion changed; re-audit the ablation'
            return original(src,np.ones((1,1),np.uint8),*a,**kw)
        cv2.erode=identity_kernel
        try:return super()._extract_contour_3d(*args,**kwargs)
        finally:cv2.erode=original


class NoErosionTracker(NoTrackingContourErosion,FabricTrackerFull):pass
class NoErosionNoReplacementTracker(NoTrackingContourErosion,NoCornerReplacement):pass


def make_tracker(k,ablation=False,no_erosion=False):
    cls=(NoErosionNoReplacementTracker if ablation else NoErosionTracker) if no_erosion else (NoCornerReplacement if ablation else FabricTrackerFull)
    return cls(intrinsics=k,max_depth=2000.,n_outer_iterations=20,n_edge_iterations=15,edge_weight=.5,edge_tolerance=.02,repulsion_iterations=500,repulsion_lr=5.,ee_poses_3d=None)


def visible_from_mesh(xyz,uv,depths):
    result=np.zeros(xyz.shape[:2],bool);H,W=depths.shape[1:]
    for t,(p,d) in enumerate(zip(uv,depths)):
        inside=np.isfinite(p).all(-1)&(p[:,0]>=0)&(p[:,0]<=W-1)&(p[:,1]>=0)&(p[:,1]<=H-1)
        xy=np.floor(np.where(inside[:,None],p,0)).astype(int)
        zs=np.stack([d[np.clip(xy[:,1]+dy,0,H-1),np.clip(xy[:,0]+dx,0,W-1)] for dy in [0,1] for dx in [0,1]])
        surface=np.min(np.where(zs>0,zs,np.inf),axis=0)
        result[t]=inside&np.isfinite(surface)&(xyz[t,:,2]<=surface+.002*xyz[t,:,2])
    return result


def prepare(scene,scale_txt):
    out=BASE/scene;out.mkdir(parents=True,exist_ok=True)
    if (out/'prepared.json').exists():return out
    z=zipfile.ZipFile(ROOT/'data/DOT/C01-10.zip');k,source_wh=camera(z,scene);wh=[612,512];ks=resize_matrix(source_wh,wh)@k
    vertices=[];depths=[];rgb=[];faces=None
    for t in range(1,121):
        v,f=read_ply(z.read(f'{scene}/template/frame{t:06d}_cam001.ply'))
        if faces is None:faces=f
        else:np.testing.assert_array_equal(f,faces)
        txt=np.loadtxt(io.BytesIO(z.read(f'{scene}/coordinates/3d/frame{t:06d}_cam001.txt')),delimiter=',')
        np.testing.assert_allclose(v,scale_txt*txt,atol=1e-4,rtol=0)
        im=cv2.imdecode(np.frombuffer(z.read(f'{scene}/images/normal_view/frame{t:06d}_cam001.jpg'),np.uint8),1)
        assert list(im.shape[1::-1])==source_wh
        rgb.append(cv2.resize(im,wh)[...,::-1].copy());vertices.append(v);depths.append(rasterize(v,f,ks,wh))
    vertices=np.stack(vertices);depths=np.stack(depths);rgb=np.stack(rgb)
    np.random.seed(0);tracker=make_tracker(ks);result=tracker.process_frame(depths[0],depths[0]>0,0);initial=result['keypoints']
    assert initial.shape==(36,3) and np.isfinite(initial).all()
    mesh=trimesh.Trimesh(vertices=vertices[0],faces=faces,process=False)
    closest,distance,face_ids=trimesh.proximity.closest_point_naive(mesh,initial)
    assert distance.max()<2.,'First-frame graph surface distance gate failed'
    binding=faces[face_ids];weights=trimesh.triangles.points_to_barycentric(vertices[0][binding],closest)
    gt=np.einsum('tnkc,nk->tnc',vertices[:,binding],weights)
    uv,_=project(gt,np.repeat(ks[None],120,0),np.repeat(np.eye(4)[None],120,0))
    visible=visible_from_mesh(gt,uv,depths)
    np.save(out/'rgb.npy',rgb);np.save(out/'depths.npy',depths)
    np.savez_compressed(out/'reference.npz',gt_world=gt,gt_uv=uv,visible=visible,initial=initial,edges=tracker.grid_edges,intrinsics=ks,bound_faces=binding,barycentric=weights,vertices=vertices,faces=faces)
    scale=float(np.median(depths[0][depths[0]>0]))
    meta=dict(scene=scene,frames=120,working_wh=wh,source_frames=[1,120],metric_units='unverified PLY mesh units',
        initialization_surface_distance_max=float(distance.max()),visible_fraction=float(visible.mean()),
        visibility='In-image reference point no more than 0.2% of its depth behind nearest positive z-buffer value in the surrounding 2x2 pixels; no predicted visibility used',
        neural_depth_scale=scale,normalization='TAPIP3D alone receives coordinates/depth divided by the first-frame positive-depth median; output is converted back to PLY units. No metric-scale claim.',
        txt_to_ply_scale=scale_txt,source_archive_sha256=sha(ROOT/'data/DOT/C01-10.zip'))
    (out/'prepared.json').write_text(json.dumps(meta,indent=2));return out


def main():
    p=argparse.ArgumentParser();p.add_argument('--scene');p.add_argument('--extra-contour',action='store_true');a=p.parse_args()
    gate=json.loads((DOC/'dot_gate.json').read_text())
    for row in gate['scenes']:
        if not row['accepted'] or (a.scene and row['scene']!=a.scene):continue
        out=prepare(row['scene'],row['txt_to_ply_scale']);ref=np.load(out/'reference.npz');depths=np.load(out/'depths.npy',mmap_mode='r')
        for stride in ([1] if a.extra_contour else [1,2,3,6]):
            ids=np.arange(0,120,stride)
            for mode in (['no_contour_erosion','no_contour_erosion_no_corner_replacement'] if a.extra_contour else ['official','no_corner_replacement']):
                dest=out/f'stride{stride}'/mode;dest.mkdir(parents=True,exist_ok=True)
                if (dest/'run.json').exists():continue
                np.random.seed(0);tracker=make_tracker(ref['intrinsics'],'no_corner_replacement' in mode,'no_contour_erosion' in mode);history=[];timings=[];modes=[]
                for t,source_id in enumerate(ids):
                    d=depths[source_id];start=time.perf_counter();result=tracker.process_frame(d,d>0,t);timings.append(time.perf_counter()-start)
                    kp=result.get('keypoints');history.append(kp if kp is not None else np.full((36,3),np.nan));modes.append(result.get('mode'))
                    if t==0:np.testing.assert_allclose(history[-1],ref['initial'],atol=1e-5,rtol=0)
                xyz=np.stack(history);uv,_=project(xyz,np.repeat(ref['intrinsics'][None],len(ids),0),np.repeat(np.eye(4)[None],len(ids),0))
                np.savez_compressed(dest/'predictions.npz',coords_world=xyz,tracks=uv,source_indices=ids)
                (dest/'run.json').write_text(json.dumps(dict(scene=row['scene'],mode=mode,stride=stride,frames=len(ids),core_seconds=sum(timings),core_fps=len(ids)/sum(timings),update_seconds=timings,frame_modes=modes,job_id=os.environ.get('SLURM_JOB_ID'),seed=0,query_init='identical official frame-zero graph',source_sha256=sha(Path(__file__))),indent=2))
                print('COMPLETE',row['scene'],stride,mode,flush=True)


if __name__=='__main__':main()
