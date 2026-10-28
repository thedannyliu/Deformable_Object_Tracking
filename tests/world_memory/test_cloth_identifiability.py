import numpy as np
import pytest

from scripts.world_memory.cloth_identifiability import (
    collision_targets, exact_frames, shared_output_bounds,
)


def test_prediction_uses_past_RGB_but_includes_current_action():
    # Full identical RGB interval [3,7); H=3: targets 6 and 7 collide.
    equal = np.zeros(10, dtype=bool); equal[3:7] = True
    actions = np.ones(10, dtype=bool)
    np.testing.assert_array_equal(np.flatnonzero(collision_targets(equal, actions, 3)), [6, 7])
    # A different current action must disambiguate t=7 despite equal past RGB.
    actions[7] = False
    np.testing.assert_array_equal(np.flatnonzero(collision_targets(equal, actions, 3)), [6])
    actions[:] = True; actions[3] = False
    np.testing.assert_array_equal(np.flatnonzero(collision_targets(equal, actions, 3)), [7])


def test_midpoint_attains_shared_MSE_bound_and_EPE_bound():
    a = np.array([[[0., 0., 0.], [0., 0., 0.]]])
    b = np.array([[[.06, 0., 0.], [0., .08, 0.]]])
    midpoint = (a+b)/2
    bounds = shared_output_bounds(a, b)
    actual_mse = (((a-midpoint)**2).mean((1, 2))+((b-midpoint)**2).mean((1, 2)))/2
    actual_epe = (np.linalg.norm(a-midpoint, axis=-1).mean(1)
                  + np.linalg.norm(b-midpoint, axis=-1).mean(1))/2
    np.testing.assert_allclose(bounds['mse'], actual_mse)
    np.testing.assert_allclose(bounds['mean_point_error'], actual_epe)
    np.testing.assert_allclose(bounds['mean_point_error'], [.035])


def test_equality_rejects_tolerance_dtype_and_shape_shortcuts():
    a = np.zeros((4, 2, 3), dtype=np.float32); b = a.copy(); b[1, 0, 0] = 1e-8
    np.testing.assert_array_equal(exact_frames(a, b), [True, False, True, True])
    with pytest.raises(ValueError):
        exact_frames(a, b.astype(np.float64))
    with pytest.raises(ValueError):
        exact_frames(a, b[:, :1])
    with pytest.raises(ValueError):
        collision_targets([True], [True], 0)


def test_longer_than_sequence_has_no_invented_or_padded_history():
    assert not collision_targets(np.ones(5, bool), np.ones(5, bool), 8).any()
