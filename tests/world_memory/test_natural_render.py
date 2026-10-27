"""An absent clean reference cannot manufacture perfect board occlusion."""
from pathlib import Path
import sys
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.natural_render import pixel_occlusion_fraction,reappearance_mask


def test_missing_clean_reference_is_unknown_not_full_or_clear():
    empty=np.zeros((2,2),dtype=bool)
    assert np.isnan(pixel_occlusion_fraction(empty,empty))
    clean=np.array([[True,True],[False,False]])
    assert pixel_occlusion_fraction(clean,empty)==1
    assert pixel_occlusion_fraction(clean,clean)==0
    assert pixel_occlusion_fraction(clean,np.array([[True,False],[False,False]]))==.5


def test_one_pixel_or_hidden_material_points_cannot_count_as_reappearance():
    result=reappearance_mask(np.array([0.,0.,0.,np.nan]),np.array([1,100,100,100]),np.array([8,0,4,8]),20,4)
    np.testing.assert_array_equal(result,[False,False,True,False])
