import sys
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'scripts'))
from lift_cached_tracks import sample_depth, lift_sequence


def test_depth_holes_and_outside_are_not_fabricated():
    depth = np.array([[1., 2., 0.], [3., 4., 5.]])
    z, valid, _ = sample_depth(depth, np.array([[.5, .5], [1., 0.], [1.5, 0.], [-.1, 0.], [np.nan, 1.]]))
    np.testing.assert_array_equal(valid, [True, True, False, False, False])
    np.testing.assert_allclose(z[:2], [2.5, 2.])
    assert np.isnan(z[2:]).all()


def test_world_coordinates_and_projection_with_nonidentity_camera():
    tracks = np.array([[[1., 1.]], [[2., 1.]]])
    depths = np.full((2, 3, 4), 2.)
    k = np.repeat(np.array([[2., 0, 1.], [0, 2., 1.], [0, 0, 1.]])[None], 2, axis=0)
    e = np.repeat(np.eye(4)[None], 2, axis=0); e[:, 0, 3] = 3.
    xyz, _, valid, _, uv = lift_sequence(tracks, depths, k, e, [4, 3])
    np.testing.assert_allclose(xyz[:, 0], [[-3., 0., 2.], [-2., 0., 2.]])
    np.testing.assert_allclose(uv, tracks)
    assert valid.all()
