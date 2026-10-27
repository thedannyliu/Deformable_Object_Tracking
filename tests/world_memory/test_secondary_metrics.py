import numpy as np
import pytest
from scripts.world_memory.secondary import _recovery_fields
from scripts.world_memory.secondary_audit import _audit_reappearance
from scripts.world_memory.secondary_report import _summary


def test_missing_predictions_are_censored_failures_without_visibility_gating():
    error=np.zeros((64,3));finite=np.ones((64,3),bool)
    finite[:,0]=False
    visible=np.ones_like(finite);known=visible.copy()
    row=_recovery_fields(error,finite,visible,known,18,.05)
    assert row['recovery_eligible_point_fraction']==1
    assert row['sustained_accurate_fraction']==2/3
    assert row['restricted_delay10_frames']==10/3
    _audit_reappearance(row,error,finite,visible,known,18,.05)
    row['sustained_accurate_fraction']=1
    with pytest.raises(AssertionError,match='Independent'):
        _audit_reappearance(row,error,finite,visible,known,18,.05)


def test_conditional_summary_exposes_denominator_and_primary_stays_strict():
    rows=[dict(method='a',source_id=str(i),score=value) for i,value in enumerate([None,.25,.75])]
    result=_summary(rows,['method'],'score',3,allow_missing=True)[0]
    assert result['sources']==2 and result['total_physical_sources']==3
    assert result['mean']==.5
    with pytest.raises(AssertionError,match='Incomplete'):
        _summary(rows,['method'],'score',3)


def test_no_eligible_sources_is_explicitly_missing_not_zero_error():
    rows=[dict(method='a',source_id=str(i),score=None) for i in range(3)]
    result=_summary(rows,['method'],'score',3,allow_missing=True)[0]
    assert result['sources']==0 and result['total_physical_sources']==3
    assert result['mean'] is None and result['ci95_low'] is None


def test_one_eligible_source_has_a_mean_without_invented_uncertainty():
    rows=[dict(method='a',source_id=str(i),score=value) for i,value in enumerate([None,.25,None])]
    result=_summary(rows,['method'],'score',3,allow_missing=True)[0]
    assert result['sources']==1 and result['total_physical_sources']==3
    assert result['mean']==.25 and result['ci95_low'] is None and result['ci95_high'] is None
