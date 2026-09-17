"""Gate all downloaded cloth scenes before new tracker comparisons."""
import io
import json
from pathlib import Path
import zipfile
import cv2
import numpy as np
from audit_dot_cloth import read_ply
ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/experiments/2026-09-16-phase2'


def camera(z,scene):
    line=next(s for s in z.read(scene+'/cam_info/calib_info.txt').decode().splitlines() if s.startswith('cam001:'))
    a=np.array(list(map(float,line.split(':')[1].split())))
    assert np.allclose(a[10:14],[1,0,0,0]) and np.allclose(a[14:17],0),'camera 1 is not identity'
    assert np.allclose(a[5:10],0),'nonzero distortion requires explicit handling'
    k=np.array([[a[0],a[4],a[1]],[0,a[0]*a[3],a[2]],[0,0,1.]])
    return k,list(map(int,a[-2:]))


def main():
    DOC.mkdir(parents=True,exist_ok=True);z=zipfile.ZipFile(ROOT/'data/DOT/C01-10.zip');rows=[]
    for i in range(1,11):
        scene=f'C{i:02}';row=dict(scene=scene,frames=120,accepted=False)
        try:
            k,wh=camera(z,scene);errors=[];scales=[];maxres=0.;faces=None
            im=cv2.imdecode(np.frombuffer(z.read(f'{scene}/images/normal_view/frame000001_cam001.jpg'),np.uint8),1)
            assert list(im.shape[1::-1])==wh,'image/calibration dimensions differ'
            for t in range(1,121):
                v,f=read_ply(z.read(f'{scene}/template/frame{t:06d}_cam001.ply'))
                if faces is None:faces=f
                else:np.testing.assert_array_equal(f,faces)
                assert (v[:,2]>0).all(),'nonpositive camera depth'
                txt=np.loadtxt(io.BytesIO(z.read(f'{scene}/coordinates/3d/frame{t:06d}_cam001.txt')),delimiter=',')
                if t==1:
                    scale=min([.5,1.,2.],key=lambda s:np.abs(v-s*txt).max())
                residual=float(np.abs(v-scale*txt).max());maxres=max(maxres,residual)
                assert residual<1e-4,'TXT-to-PLY fixed scale mismatch'
                uv=np.loadtxt(io.BytesIO(z.read(f'{scene}/coordinates/2d/frame{t:06d}_cam001.txt')),delimiter=',')
                proj=v@k.T;proj=proj[:,:2]/proj[:,2:];errors.extend(np.linalg.norm(proj-uv,axis=-1))
                scales.append([float(np.median(np.linalg.norm(proj-uv*s,axis=-1))) for s in [.5,1.,2.]])
            row.update(txt_to_ply_scale=scale,scale_max_residual=maxres,source_wh=wh,
                reprojection_p50_p99=np.quantile(errors,[.5,.99]).tolist(),
                diagnostic_2d_scale_candidates=[.5,1.,2.],diagnostic_2d_scale_median_errors=np.median(scales,axis=0).tolist())
            row['accepted']=row['reprojection_p50_p99'][1]<2
            row['reason']='Passed unmodified-coordinate gate' if row['accepted'] else 'Reprojection P99 >=2 source pixels; no inferred 2D scaling applied'
        except Exception as e:row['reason']=str(e)
        rows.append(row);print(json.dumps(row),flush=True)
    (DOC/'dot_gate.json').write_text(json.dumps(dict(protocol='120 frames; no tracker outcomes used; strict source-coordinate gate',scenes=rows,accepted=[r['scene'] for r in rows if r['accepted']]),indent=2))


if __name__=='__main__':main()
