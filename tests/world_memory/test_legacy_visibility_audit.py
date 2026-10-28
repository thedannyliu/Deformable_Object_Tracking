import numpy as np
import pytest

from scripts.world_memory.legacy_visibility_audit import completion_counts, eligible_points, select_reference_source


def test_eligibility_window_uses_fifteen_known_visible_frames_inclusive_endpoint():
    visible = np.ones((200, 8), dtype=bool); known = visible.copy()
    # L18 starts at50 and ends at64 inclusive;65 must not affect eligibility.
    known[64, 0] = False; known[65, 1] = False
    result = eligible_points(visible, known, 18)
    np.testing.assert_array_equal(result, [False, True, True, True, True, True, True, True])
    visible[50, 2] = False
    assert not eligible_points(visible, known, 18)[2]


def test_expanded_reference_grid_counts_actual_frames_and_paired_rays():
    cases = [dict(kind=kind, seed=seed, frames=200, points=8)
             for kind in ['rope', 'rigid'] for seed in range(10000, 10100)]
    assert completion_counts(cases) == dict(cases_total=200, frames_total=40000,
                                          native_and_independent_analytic_rays=320000)
    assert completion_counts(cases[:3])['native_and_independent_analytic_rays'] == 4800


def test_reference_accounting_rejects_duplicate_physical_sources_and_empty_audit():
    case = dict(kind='rope', seed=10000, frames=200, points=8)
    with pytest.raises(ValueError, match='unique'):
        completion_counts([case, case])
    with pytest.raises(ValueError, match='nonempty'):
        completion_counts([])


def test_reference_selection_keeps_split_and_kind_identity_and_fails_closed():
    val = dict(kind='rope', seed=7, split='val', output='validation')
    test = dict(kind='rope', seed=7, split='test', output='held-out')
    rigid = dict(kind='rigid', seed=7, split='test', output='other-object')
    manifest = dict(sources=[val, test, rigid])
    assert select_reference_source(manifest, 'rope', 7, 'val') is val
    assert select_reference_source(manifest, 'rope', 7, 'test') is test
    with pytest.raises(ValueError, match='exactly one'):
        select_reference_source(manifest, 'rope', 8, 'test')
    with pytest.raises(ValueError, match='exactly one'):
        select_reference_source(dict(sources=[test, test]), 'rope', 7, 'test')
    with pytest.raises(ValueError, match='val or test only'):
        select_reference_source(manifest, 'rope', 7, 'train')
