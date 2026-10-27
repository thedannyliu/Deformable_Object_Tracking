import numpy as np
from scipy.spatial.transform import Rotation
from scripts.world_memory.rigid_pose import point_pose,pose_errors


def _geometry():
    return np.array([[-.1,-.08,0],[.1,-.08,0],[-.1,.08,0],[.1,.08,0],
                     [-.02,-.02,.01],[.02,-.02,.01],[-.02,.02,.01],[.02,.02,.01]])


def test_fixed_id_pose_recovers_planar_rotation_translation_and_wraparound():
    canonical=_geometry();yaw=np.array([np.pi-.01,-np.pi+.01,.7])
    rotation=Rotation.from_euler('z',yaw);origin=np.array([[.2,.3,.1],[.1,-.2,.1],[0,.1,.2]])
    points=np.einsum('tij,pj->tpi',rotation.as_matrix(),canonical)+origin[:,None]
    quat=rotation.as_quat();truth=np.c_[origin,quat[:,[3,0,1,2]]]
    measured,angle,residual,valid=point_pose(canonical,points)
    np.testing.assert_allclose(measured,origin,atol=1e-12)
    np.testing.assert_allclose(angle,yaw,atol=1e-12)
    assert valid.all() and np.max(residual)<1e-12
    error=pose_errors(canonical,points,truth)
    assert np.max(error['translation_epe_normalized'])<1e-12
    assert np.max(error['yaw_error_degrees'])<1e-10
    changed=truth.copy();other=Rotation.from_euler('z',[-np.pi+.01,-np.pi+.01,.7]).as_quat()
    changed[:,3:]=other[:,[3,0,1,2]]
    assert np.isclose(pose_errors(canonical,points,changed)['yaw_error_degrees'][0],.02*180/np.pi)


def test_missing_or_collapsed_points_are_failures_without_reassigning_identity():
    canonical=_geometry();points=np.stack([canonical,canonical,canonical])
    points[0,0]=np.nan;points[1]=0
    truth=np.tile([0,0,0,1,0,0,0],(3,1));before=points.copy()
    error=pose_errors(canonical,points,truth)
    np.testing.assert_array_equal(error['pose_coverage'],[0,0,1])
    np.testing.assert_array_equal(error['translation_epe_normalized'],[1,1,0])
    np.testing.assert_array_equal(error['yaw_error_degrees'],[180,180,0])
    np.testing.assert_array_equal(points,before)
    permuted=canonical[[1,0,2,3,4,5,6,7]]
    assert point_pose(canonical,permuted)[2]>.01
