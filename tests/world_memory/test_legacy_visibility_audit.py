import numpy as np

from scripts.world_memory.legacy_visibility_audit import eligible_points


def test_eligibility_window_uses_fifteen_known_visible_frames_inclusive_endpoint():
    visible = np.ones((200, 8), dtype=bool); known = visible.copy()
    # L18 starts at50 and ends at64 inclusive;65 must not affect eligibility.
    known[64, 0] = False; known[65, 1] = False
    result = eligible_points(visible, known, 18)
    np.testing.assert_array_equal(result, [False, True, True, True, True, True, True, True])
    visible[50, 2] = False
    assert not eligible_points(visible, known, 18)[2]
