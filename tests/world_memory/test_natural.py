"""Natural-occluder ray semantics, including parallel axes and future endpoints."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.natural import covered_by_box, development_scene, development_action, longest_run,source_selection


def test_baffle_intersection_uses_segment_not_infinite_ray():
    points = np.array([[0, 0, 0], [0, 0, 1.5], [3, 0, 0], [0, 0, -2]])
    result = covered_by_box(np.array([0, 0, 2]), points, np.zeros(3), np.array([.5, .5, .5]))
    np.testing.assert_array_equal(result, [True, False, False, True])
    # Parallel ray outside x slab must not be labelled occluded.
    assert not covered_by_box(np.array([2, 0, 2]), np.array([[2, 0, -2]]), np.zeros(3), np.ones(3)).any()


def test_visual_baffle_cannot_create_contacts():
    xml, _ = development_scene('rope', 40000)
    tree = ET.fromstring(xml)
    board = tree.find(".//geom[@name='visual_baffle']")
    assert board.attrib['contype'] == board.attrib['conaffinity'] == '0'
    assert board.attrib['group'] == '5'
    assert len(tree.findall('.//joint')) == len(ET.fromstring(development_scene('rope', 40000, baffle=False)[0]).findall('.//joint'))


def test_disjoint_hidden_frames_do_not_count_as_long_memory_interval():
    start, stop = longest_run([True]*8+[False]+[True]*8)
    assert stop-start == 8
    assert longest_run([False]*10) == (0, 0)


def test_development_geometry_is_explicit_and_default_reproducible():
    original = development_scene('rope', 40000)[0]
    assert original == development_scene('rope', 40000, settings={})[0]
    configured, center = development_scene('rope', 40000, settings={'initial_y': -.32, 'baffle_center': [0, -.03, .16], 'baffle_half': [.4, .16, .01]})
    assert center[1] < -.30
    board = ET.fromstring(configured).find(".//geom[@name='visual_baffle']")
    np.testing.assert_array_equal(np.fromstring(board.attrib['size'], sep=' '), [.4, .16, .01])


def test_broad_paddles_keep_sweeping_contact_plane_and_explicit_dimensions():
    settings = {'paddle_half': [.16, .025, .06], 'tool_x': {'rope': .14}, 'tool_lag': .04}
    xml, center = development_scene('rope', 40000, tool='box', settings=settings)
    for name in ['left_tool', 'right_tool']:
        geom = ET.fromstring(xml).find(f".//geom[@name='{name}']")
        assert geom.attrib['type'] == 'box'
        np.testing.assert_array_equal(np.fromstring(geom.attrib['size'], sep=' '), [.16, .025, .06])
    action = development_action('rope', 'box', center, 70, settings)
    np.testing.assert_allclose(action[:, 2], .06)
    assert action[0, 1] > action[1, 1]


def test_tools_withdraw_after_contact_without_state_feedback():
    center=np.array([0.,-.35]);settings={'motion_start_frame':32,'motion_frames':88,'tool_z':.02,'withdraw_start':120}
    early=development_action('rope','box',center,31,settings)
    np.testing.assert_array_equal(early,development_action('rope','box',center,0,settings))
    late=development_action('rope','box',center,150,settings)
    np.testing.assert_allclose(late[:,2],.32)
    np.testing.assert_allclose(late[:,0],[-.6,.6])


def test_source_shards_are_disjoint_and_preserve_original_default():
    assert source_selection({})==(['rope','rigid'],[40000,40001,40002])
    settings={'kinds':['rope'],'seeds':list(range(50000,50064))}
    shards=[source_selection(settings,i,4)[1] for i in range(4)]
    assert sorted(s for shard in shards for s in shard)==settings['seeds']
    assert len(set(s for shard in shards for s in shard))==64
