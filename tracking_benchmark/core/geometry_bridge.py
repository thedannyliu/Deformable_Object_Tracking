"""Explicit OpenCV world-to-camera geometry and pixel-center resize transforms."""
import numpy as np

def resize_matrix(source_wh, target_wh):
    sx, sy = np.asarray(target_wh, float) / np.asarray(source_wh, float)
    return np.array([[sx, 0, (sx-1)/2], [0, sy, (sy-1)/2], [0, 0, 1.]])

def transform_uv(uv, matrix):
    uv = np.asarray(uv)
    h = np.concatenate([uv, np.ones_like(uv[..., :1])], axis=-1)
    out = h @ matrix.T
    return out[..., :2] / out[..., 2:]

def lift(uv, depth, intrinsic, extrinsic):
    ray = np.linalg.solve(intrinsic, np.r_[uv, 1.]) * depth
    return (np.linalg.inv(extrinsic) @ np.r_[ray, 1.])[:3]

def project(xyz, intrinsics, extrinsics):
    cam = np.einsum('tij,tnj->tni', extrinsics[:,:3,:3], xyz) + extrinsics[:,None,:3,3]
    image = np.einsum('tij,tnj->tni', intrinsics, cam)
    with np.errstate(invalid='ignore', divide='ignore'):
        uv = image[...,:2] / image[...,2:]
    return uv, cam[...,2]

def align_camera_poses(local_w2c, global_w2c):
    """Fit SE(3) on camera-to-world pose blocks; no scale fit or depth correction.

    Minimize sum ||A @ C_local - C_global||_F^2 with A in SE(3).
    C is camera-to-world, avoiding ambiguous extrinsic left/right multiplication.
    """
    local, glob = np.linalg.inv(local_w2c), np.linalg.inv(global_w2c)
    lc, gc = local[:,:3,3], glob[:,:3,3]
    cross = np.einsum('tij,tkj->ik', glob[:,:3,:3], local[:,:3,:3])
    cross += (gc-gc.mean(0)).T @ (lc-lc.mean(0))
    u, _, vt = np.linalg.svd(cross)
    r = u @ np.diag([1.,1.,np.linalg.det(u@vt)]) @ vt
    a = np.eye(4); a[:3,:3] = r; a[:3,3] = gc.mean(0)-r@lc.mean(0)
    residual = np.linalg.norm(a @ local - glob, axis=(1,2))
    return a, residual
