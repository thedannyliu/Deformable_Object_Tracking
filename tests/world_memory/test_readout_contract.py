import numpy as np
from scripts.world_memory.probes import bank_features,ordered_bank_features
from scripts.world_memory.state_evaluate import position_errors


def test_bank_readout_has_no_future_feature_access():
    rng=np.random.default_rng(2)
    before=rng.normal(size=(40,4,32,32)).astype(np.float32)
    after=before.copy();after[20:]=100
    assert np.array_equal(bank_features(before)[:20],bank_features(after)[:20])
    assert not np.array_equal(bank_features(before)[20:],bank_features(after)[20:])
    assert ordered_bank_features(before).shape==(40,2304)
    assert np.array_equal(ordered_bank_features(before)[:20],ordered_bank_features(after)[:20])


def test_missing_and_nonfinite_points_are_position_failures():
    target=np.zeros((1,3,3));prediction=np.array([[[.03,.04,0],[np.nan,0,0],[2.,0,0]]])
    error,finite,scored=position_errors(prediction,target,.1)
    assert np.allclose(scored,[[.5,1.,1.]])
    assert np.array_equal(finite,[[True,False,True]])
    assert error[0,2]==20
