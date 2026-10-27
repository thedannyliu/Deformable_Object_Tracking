import numpy as np
import pytest
from scripts.world_memory.readout_audit import measure,windows,Audit,h1_effect


def inputs():
    return (np.zeros((64,32)),np.zeros((64,8,3)),np.ones((64,8),bool),
            np.ones((64,8),bool),np.full((64,8,2),64.))


def test_hidden_classification_never_removes_a_position_failure():
    pred,truth,visible,known,uv=inputs();pred[:,:24]=.1
    result=measure(pred,truth,visible,known,uv,18,1.,windows(18)['masked'])
    assert result['visibility_accuracy']==1 # predicts hidden under compositor
    assert result['epe_normalized_clipped']==pytest.approx(np.sqrt(.03))
    assert result['pck05']==0 and result['coverage']==1


def test_missing_position_is_penalized_even_with_unknown_visibility():
    pred,truth,visible,known,uv=inputs();pred[:,:3]=np.nan;known[:,0]=False
    result=measure(pred,truth,visible,known,uv,40,1.,windows(40)['masked'])
    assert result['epe_normalized_clipped']==1/8
    assert result['pck05']==7/8 and result['coverage']==7/8
    assert result['epe_normalized_unclipped']==0


def test_independent_auditor_rejects_changed_values_and_null_denominators():
    audit=Audit();audit.matches({'score':.2},{'score':.2})
    with pytest.raises(AssertionError,match='numeric mismatch'):
        audit.matches({'score':.3},{'score':.2})
    with pytest.raises(AssertionError,match='denominator mismatch'):
        audit.matches({'score':0.},{'score':None})


def test_h1_selection_uses_validation_and_does_not_count_training_seeds_as_sources():
    rows=[]
    for split in ['val','test']:
        for seed in range(3):
            for source in range(100):
                scores=dict(action_only=.2 if split=='val' else 0.,action_matched64=.3,
                            last_seen_estimated=.05 if split=='val' else .5,velocity_estimated=.4,
                            generated_shuffled_trained_probe=.6,generated_bank_trained_probe=.1,
                            oracle_last_seen_GT=0.,current_observation=0.)
                rows.extend(dict(kind='rope',split=split,seed=seed,source_id=f'{split}/{source}',method=method,epe=value) for method,value in scores.items())
    result,selections=h1_effect('rope',rows)
    assert result['independent_sources']==100
    assert result['mean_difference']==pytest.approx(-.4)
    assert all(x['selected']=='last_seen_estimated' for x in selections.values())
