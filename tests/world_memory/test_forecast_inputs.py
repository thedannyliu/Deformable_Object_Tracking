"""Future RGB and physical-reference data cannot enter forecast initialization."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.forecast import read_forecast_inputs


def test_forecast_reader_excludes_future_images_and_reference_state(tmp_path):
    rgb=np.zeros((200,128,128,3),np.uint8)
    controls=np.zeros((200,6),np.float32)
    np.savez_compressed(tmp_path/'episode.npz',rgb_clean=rgb,robot_actions=controls,
                        material_positions_3d=np.zeros((200,8,3)))
    first=read_forecast_inputs(tmp_path,18)
    rgb[32:]=255
    np.savez_compressed(tmp_path/'episode.npz',rgb_clean=rgb,robot_actions=controls,
                        material_positions_3d=np.full((200,8,3),1234567.))
    second=read_forecast_inputs(tmp_path,18)
    assert first.rgb_prefix.shape==(32,128,128,3)
    assert np.array_equal(first.rgb_prefix,second.rgb_prefix)
    assert np.array_equal(first.controls,second.controls)
    assert set(vars(first))=={'rgb_prefix','controls','prefix_frames'}
    assert np.array_equal(np.flatnonzero(first.controls[:,-1]),np.arange(32,50))
