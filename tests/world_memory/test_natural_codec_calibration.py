import numpy as np
import pytest
from scripts.world_memory.natural_codec_audit import blue_readout, scores, geometry_rgb_mse, validate_codec_operations


def test_perfect_rgb_can_have_low_blue_readout_iou_when_board_is_blue_gray():
    reference=np.full((2,16,16,3),[90,130,180],np.uint8)
    reference[:,6:10,6:10]=[40,50,250]
    object_gt=np.zeros((2,16,16),bool);object_gt[:,6:10,6:10]=True
    # This detects the measurement failure without changing model outputs:
    # a pixel-perfect reconstruction still marks the gray-blue board as rope.
    measured=scores(object_gt,blue_readout(reference),minimum=4)
    assert measured['mean_iou']==.0625
    assert geometry_rgb_mse(reference.copy(),reference,object_gt,minimum=4)==0.


def test_visible_object_metric_does_not_hide_small_object_loss_in_background():
    reference=np.zeros((2,16,16,3),np.uint8);reference[:,6:10,6:10]=[0,0,255]
    prediction=np.zeros_like(reference)
    object_gt=np.zeros((2,16,16),bool);object_gt[:,6:10,6:10]=True
    assert np.isclose(geometry_rgb_mse(prediction,reference,object_gt,minimum=4),1/3)
    assert geometry_rgb_mse(prediction,reference,np.zeros_like(object_gt),minimum=4) is None


def test_codec_only_counts_exclude_dynamics_attention_and_require_decoder_calls():
    validate_codec_operations(dict(encoder=2,decoder=6),['dynamics.temporal_attention'],2)
    with pytest.raises(AssertionError):
        validate_codec_operations(dict(encoder=2,decoder=6,dynamics=1),['dynamics.attention'],2)
    with pytest.raises(AssertionError):
        validate_codec_operations(dict(encoder=2,decoder=5),['dynamics.attention'],2)
    with pytest.raises(AssertionError):
        validate_codec_operations(dict(encoder=2,decoder=6),['decoder.attention'],2)
