"""Protect independent physical observations, visibility and missing-candidate contracts."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from evaluate_material_cue_controls import project_predictions, union_measure
from metrics import evaluate


def test_repeated_query_copies_never_enter_position_denominator(tmp_path):
    # The last query copy is deliberately wrong. Only two subsequent physical
    # observations should be scored, regardless of three model updates per image.
    raw=np.zeros((9,1,2));raw[2]=999;raw[5]=[20,0];raw[8]=np.nan
    path=tmp_path/'p.npz';np.savez(path,tracks=raw,visible=np.zeros((9,1),bool),queries=np.array([[0,0,0.]]),point_ids=['material7'])
    p,indices=project_predictions(np.load(path),3,3)
    assert indices.tolist()==[2,5,8]
    gt=np.array([[[0,0]],[[20,0]],[[40,0]]]);visible=np.ones((3,1),bool)
    m=evaluate(gt,visible,p['tracks'],p['visible'],p['queries'][:,0],256,256)
    assert m['position_count']==2 and m['pck']['4']==.5 and m['missing_rate']==.5
    assert m['pred_visible_recall']==0 # Hidden successful localization still counts for PCK.


def test_union_is_gt_only_and_does_not_count_unknown_or_missing_as_success():
    gt=dict(tracks=np.array([[[0.,0]],[[20,0]],[[40,0]],[[60,0]]]),visible=np.ones((4,1),bool),position_labeled=np.ones((4,1),bool),visibility_labeled=np.array([[1],[1],[0],[1]],bool))
    a=dict(tracks=np.array([[[0.,0]],[[20,0]],[[40,0]],[[np.nan,np.nan]]]),visible=np.zeros((4,1),bool))
    b=dict(tracks=np.array([[[0.,0]],[[100,0]],[[40,0]],[[np.nan,np.nan]]]),visible=np.ones((4,1),bool))
    result=union_measure(gt,[a,b],np.array([[0.,0,0]]),[256,256])
    assert result['moving']==dict(count=2,pck4=.5)
    assert result['all_visible']['count']==2
    assert result['adjacent_step']['count']==2
