from pathlib import Path
import sys
import xml.etree.ElementTree as ET
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.natural import development_scene


def test_extended_back_workspace_is_explicit_and_legacy_default_stays_fixed():
    default,_=development_scene('rigid',40000)
    extended,_=development_scene('rigid',40000,settings=dict(front_wall_y=-.70,back_wall_y=.75))
    a=ET.fromstring(default);b=ET.fromstring(extended)
    assert a.find(".//geom[@name='wall_back']").get('pos')=='0 .48 .05'
    assert b.find(".//geom[@name='wall_back']").get('pos')=='0 0.75 .05'
    assert b.find(".//geom[@name='wall_front']").get('pos')=='0 -0.7 .05'
