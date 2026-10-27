import numpy as np
import pytest
from scripts.world_memory.final_report import _effect,_holm,_source_summary
from scripts.world_memory.generated_probes import _rows


def test_three_model_seeds_do_not_multiply_independent_source_count():
    values={f'source{i}':[.1,.1,.1] for i in range(100)}
    result=_source_summary({('rope','occlusion','gru',18,'masked'):values})[0]
    assert result['sources']==100 and result['model_seeds']==3
    assert abs(result['mean']-.1)<1e-12
    values['source0']=[.1,.1]
    with pytest.raises(AssertionError):_source_summary({('rope','occlusion','gru',18,'masked'):values})


def test_zero_paired_effect_and_holm_family():
    assert _effect(np.zeros(40))['permutation_p']==1
    rows=[dict(permutation_p=p) for p in [.01,.04,.03]]
    _holm(rows)
    assert np.allclose([r['holm_adjusted_p'] for r in rows],[.03,.06,.06])


def test_heldout_rows_cannot_fit_generated_probe():
    with pytest.raises(AssertionError,match='Held-out'):_rows('/missing','/missing','rope',0,'clean','test')
