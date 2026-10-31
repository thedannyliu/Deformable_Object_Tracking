import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tracking_benchmark.core.geometry_bridge import resize_matrix, transform_uv, lift, project, align_camera_poses

def test_resize_lift_project_roundtrip_with_camera_motion():
    k=np.array([[530.,0,320],[0,520,240],[0,0,1]])
    e=np.eye(4);theta=.31;e[:3,:3]=[[np.cos(theta),0,np.sin(theta)],[0,1,0],[-np.sin(theta),0,np.cos(theta)]];e[:3,3]=[.4,-.2,.1]
    uv=np.array([543.4285,104.9524]);a=resize_matrix([640,480],[512,384])
    scaled=transform_uv(uv,a);world=lift(scaled,2.3,a@k,e)
    result,z=project(world[None,None],(a@k)[None],e[None])
    np.testing.assert_allclose(transform_uv(result[0,0],np.linalg.inv(a)),uv,atol=1e-9)
    np.testing.assert_allclose(z,2.3)

def test_se3_alignment_recovers_known_transform():
    from scipy.spatial.transform import Rotation
    rng=np.random.default_rng(12)
    c=np.repeat(np.eye(4)[None],4,axis=0);c[:,:3,:3]=Rotation.random(4,random_state=rng).as_matrix();c[:,:3,3]=rng.normal(size=(4,3))
    a=np.eye(4);a[:3,:3]=Rotation.from_rotvec([.2,.3,-.1]).as_matrix();a[:3,3]=[2,-1,.5]
    fit,res=align_camera_poses(np.linalg.inv(c),np.linalg.inv(a@c))
    np.testing.assert_allclose(fit,a,atol=1e-9);np.testing.assert_allclose(res,0,atol=1e-9)
