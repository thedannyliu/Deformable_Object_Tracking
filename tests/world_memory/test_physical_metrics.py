import numpy as np
from scripts.world_memory.physical_metrics import trajectory_values,recovery_after_unmask


def _reference():
    xyz=np.zeros((64,8,3));xyz[:,:,0]=np.arange(8)*.01
    return dict(material_positions_3d=xyz,point_ids=[str(i) for i in range(8)],
                point_visible_clean=np.ones((64,8),bool),visibility_known=np.ones((64,8),bool))


def test_shape_agreement_cannot_hide_a_fixed_material_identity_reversal():
    reference=_reference();prediction=reference['material_positions_3d'][:,::-1].copy()
    rows,_=trajectory_values(prediction,reference,18,1.)
    metrics={(window,name):value for window,name,value in rows}
    assert metrics['all32_95','pair_distance_error']<1e-10
    assert metrics['all32_95','epe_clipped']>.03


def test_missing_positions_fail_and_remain_in_position_and_shape_denominators():
    reference=_reference();prediction=reference['material_positions_3d'].copy();prediction[:,0]=np.nan
    rows,recovery=trajectory_values(prediction,reference,40,1.)
    metrics={(window,name):value for window,name,value in rows}
    assert metrics['all32_95','coverage']==7/8
    assert metrics['all32_95','epe_clipped']==1/8
    assert metrics['all32_95','pair_distance_error']==1/4
    assert recovery['eligible'][0] and not recovery['recovered'][0]
    assert recovery['restricted_delay_frames'][0]==10


def test_recovery_requires_five_consecutive_correct_steps_and_reports_censoring():
    errors=np.zeros((64,8));finite=np.ones((64,8),bool);known=np.ones((64,8),bool)
    errors[18:21,0]=.2;errors[18:33:2,1]=.2;known[22,2]=False
    result=recovery_after_unmask(errors,finite,np.ones_like(known),known,18)
    assert result['recovered'][0] and result['restricted_delay_frames'][0]==3
    assert not result['recovered'][1] and result['restricted_delay_frames'][1]==10
    assert not result['eligible'][2] and np.isnan(result['restricted_delay_frames'][2])
