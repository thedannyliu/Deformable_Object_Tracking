"""Paired worlds cannot leak variant through post-release controls/topology."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.cloth_counterfactual import matched_scene,command,set_grasps_active


def test_same_mesh_with_all_grasps_released_and_identical_later_controls():
    center=np.array([.01,-.45]);tree=ET.fromstring(matched_scene(center))
    assert tree.find('.//flexcomp/pin') is None
    assert len(tree.findall('.//equality/connect'))==4
    assert [g.attrib['name'] for g in tree.findall('.//equality/connect')]==[f'grasp{k}' for k in range(4)]
    assert tree.find(".//geom[@name='visual_baffle']").attrib['contype']=='0'
    assert not np.array_equal(command(center,'left_over_right',30)[0],command(center,'right_over_left',30)[0])
    for frame in [75,90,120,190,229]:
        a,aa=command(center,'left_over_right',frame);b,ba=command(center,'right_over_left',frame)
        np.testing.assert_array_equal(a,b);assert not aa and not ba


def test_release_preserves_implicit_mesh_equality():
    active=np.ones(5,dtype=int)
    set_grasps_active(active,np.array([0,1,2,3]),False)
    np.testing.assert_array_equal(active,[0,0,0,0,1])
