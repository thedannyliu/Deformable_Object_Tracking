import numpy as np
import pytest

from scripts.world_memory.pretrained_occlusion import causal_support, observed_rgb, pack_patch, unpack_patch


def test_timed_mask_does_not_change_source_or_clear_frames():
    rgb = np.full((96, 12, 12, 3), 17, np.uint8)
    source = dict(frames=96, window=[40, 64], partial=[2, 3, 8, 5], full=[1, 1, 10, 10])
    out = observed_rgb(rgb, source, 'partial')
    assert np.all(rgb == 17)
    assert np.array_equal(out[:40], rgb[:40]) and np.array_equal(out[64:], rgb[64:])
    assert np.all(out[40:64, 3:5, 2:8] == 0)
    assert np.array_equal(np.flatnonzero(np.any(out != rgb, axis=(1, 2, 3))), np.arange(40, 64))


@pytest.mark.parametrize('dtype', [np.uint8, np.float32])
def test_patch_round_trip_preserves_bits_and_causal_boundaries(dtype):
    clean = np.arange(96*6).reshape(96, 2, 3).astype(dtype)
    branch = clean.copy(); branch[41:73] = 0
    support = causal_support(dict(frames=96, window=[40, 64]), 9)
    assert list(support) == list(range(41, 73))
    ids, values = pack_patch(clean, branch, support)
    assert unpack_patch(clean, ids, values).tobytes() == branch.tobytes()
    branch[40] = 0
    with pytest.raises(ValueError, match='Unexpected causal'):
        pack_patch(clean, branch, support)


def test_patch_rejects_post_washout_difference_and_empty_round_trip():
    clean = np.ones((96, 3), np.float32)
    support = causal_support(dict(frames=96, window=[40, 64]), 9)
    ids, values = pack_patch(clean, clean.copy(), support)
    assert len(ids) == 0 and np.array_equal(unpack_patch(clean, ids, values), clean)
    changed = clean.copy(); changed[73, 0] = 2
    with pytest.raises(ValueError, match='Unexpected causal'):
        pack_patch(clean, changed, support)
