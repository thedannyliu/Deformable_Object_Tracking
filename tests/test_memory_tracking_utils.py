import sys
from pathlib import Path

import numpy as np
import pytest
import torch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tracking_benchmark.adapters.memory_tracking_utils import observation_frames,expand_to_source,sample_dense,spatial_correlation_reference


def test_wiping_schedule_preserves_original_frame102_query():
    frames=observation_frames(393,102,'chat_sparse',[108,114,392])
    assert frames.tolist()==[102,108,114,392]
    values=np.array([[[10.,20.]],[[11.,21.]],[[12.,22.]],[[13.,23.]]])
    full=expand_to_source(values,frames,393)
    assert np.isnan(full[:102]).all() and np.isnan(full[103]).all()
    assert np.array_equal(full[392],values[-1])
    assert observation_frames(393,102,'native').tolist()==list(range(102,393))


def test_invalid_duplicate_prequery_and_fractional_frames_rejected():
    for frames in [[108,108],[108,102],[100,108],[108.5],[393]]:
        with pytest.raises(ValueError):observation_frames(393,102,'chat_sparse',frames)
    with pytest.raises(ValueError):expand_to_source(np.zeros((2,1,2)),[102],393)


def test_boolean_visibility_is_not_interpolated():
    out=expand_to_source(np.array([[True],[False]]),[102,108],393,False)
    assert out.dtype==bool and out[102,0] and out.sum()==1


def test_exact_subpixel_query_sampling():
    field=torch.arange(12,dtype=torch.float32).view(1,1,3,4)
    uv=np.array([[0,0],[3,2],[1.5,.5]],np.float32)
    assert torch.allclose(sample_dense(field,uv)[0,:,0],torch.tensor([0.,11.,3.5]))


def test_correlation_shift_direction_and_channel_sum():
    left=torch.ones(1,2,3,3)
    right=torch.zeros_like(left);right[0,0,1,2]=2;right[0,1,1,2]=3
    out=spatial_correlation_reference(left,right,3)
    assert out.shape==(1,3,3,3,3)
    assert out[0,1,2,1,1]==5  # target is one pixel to the right
    assert out[0,1,0,1,1]==0
    assert out[0,1,1,1,2]==5  # same-position target
    assert out[0,1,2,1,2]==0  # outside the image, zero padding
