"""An absent clean reference cannot manufacture perfect board occlusion."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.natural_render import pixel_occlusion_fraction


def test_missing_clean_reference_is_unknown_not_full_or_clear():
    empty=np.zeros((2,2),dtype=bool)
    assert np.isnan(pixel_occlusion_fraction(empty,empty))
    clean=np.array([[True,True],[False,False]])
    assert pixel_occlusion_fraction(clean,empty)==1
    assert pixel_occlusion_fraction(clean,clean)==0
    assert pixel_occlusion_fraction(clean,np.array([[True,False],[False,False]]))==.5
