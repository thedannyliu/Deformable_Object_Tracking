import numpy as np
import pytest

from scripts.world_memory.natural_ray_audit import primitive_hits, ray_labels


def test_box_parallel_inside_and_miss():
    o = np.array([[0, 0, 3], [0, 0, 0], [2, 0, 3]], float)
    d = np.array([[0, 0, -1], [1, 0, 0], [0, 0, -1]], float)
    np.testing.assert_allclose(primitive_hits('box', o, d, [1, 1, 1]), [2, 1, np.inf])


def test_capsule_cylinder_spherical_end_and_interior_exit():
    o = np.array([[2, 0, 0], [0, 0, 2], [0, 0, 0], [2, 2, 0]], float)
    d = np.array([[-1, 0, 0], [0, 0, -1], [1, 0, 0], [0, 0, 1]], float)
    np.testing.assert_allclose(primitive_hits('capsule', o, d, [.1, .4, 0]), [1.9, 1.5, .1, np.inf], atol=1e-13)


def test_plane_and_ray_direction_validation():
    o = np.array([[0, 0, 1], [0, 0, 1]], float)
    d = np.array([[0, 0, -1], [1, 0, 0]], float)
    np.testing.assert_allclose(primitive_hits('plane', o, d, [1, 1, .1]), [1, np.inf])
    with pytest.raises(ValueError):
        primitive_hits('plane', o, d*2, [1, 1, .1])


def test_sphere_near_far_inside_and_miss():
    o = np.array([[0, 0, 2], [0, 0, 0], [2, 0, 2]], float)
    d = np.array([[0, 0, -1], [1, 0, 0], [0, 0, -1]], float)
    np.testing.assert_allclose(primitive_hits('sphere', o, d, [.1, 0, 0]), [1.9, .1, np.inf], atol=1e-13)


def test_cylinder_flat_end_distinct_from_capsule():
    o = np.array([[2, 0, 0], [0, 0, 2], [0, 0, 0], [2, 2, 2]], float)
    d = np.array([[-1, 0, 0], [0, 0, -1], [1, 0, 0], [0, 0, -1]], float)
    np.testing.assert_allclose(primitive_hits('cylinder', o, d, [.1, .4, 0]), [1.9, 1.6, .1, np.inf], atol=1e-13)


def test_exact_surface_hidden_unknown_and_out_of_frame_distinct():
    gap = np.array([0, .01, -.01, np.inf, 0.])
    inside = np.array([True, True, True, True, False])
    visible, known = ray_labels(gap, inside, 1e-6)
    np.testing.assert_array_equal(visible, [True, False, False, False, False])
    np.testing.assert_array_equal(known, [True, True, False, False, True])
