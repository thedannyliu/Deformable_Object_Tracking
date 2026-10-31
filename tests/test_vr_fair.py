import sys
from pathlib import Path
import numpy as np
import pytest
if not (Path(__file__).resolve().parents[1]/'external/tapnet/tapnet/tapvid/evaluation_datasets.py').exists():
    pytest.skip('Requires pinned external/tapnet metric source', allow_module_level=True)

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tracking_benchmark.campaigns.vr_fair_report import reappearance_windows,score_arrays,stratified
from tracking_benchmark.campaigns.vr_fair_worker import command
from tracking_benchmark.evaluation.vr_official_metrics import score as official_score
from tracking_benchmark.evaluation.metrics import evaluate
from tracking_benchmark.campaigns.vr_fair_visualize import select_example
from tracking_benchmark.campaigns.vr_fair_worker import MODELS
from tracking_benchmark.campaigns.vr_fair_prepare import verified_member
from tracking_benchmark.campaigns.vr_fair_worker import run as run_worker


def test_hidden_prediction_does_not_hide_position_error_or_missing():
    gt=dict(tracks=np.zeros((4,1,2)),visible=np.ones((4,1),bool),
            position_labeled=np.ones((4,1),bool),visibility_labeled=np.ones((4,1),bool))
    pred=dict(tracks=np.zeros((4,1,2)),visible=np.zeros((4,1),bool))
    pred['tracks'][2,0]=100;pred['tracks'][3,0]=np.nan
    m=score_arrays(gt,pred,np.array([[0,0,0]]),[256,256])
    assert m['pck']['4']==1/3
    assert m['correct_visible4']==0
    assert m['missing_rate']==1/3


def test_unknown_and_out_of_frame_break_reappearance_events():
    visible=np.array([1,0,0,0,1,1,1,1,1],bool)[:,None]
    known=np.ones_like(visible);inside=np.ones_like(visible)
    assert reappearance_windows(visible,known,inside)==[(0,4,9)]
    known[2]=False
    assert reappearance_windows(visible,known,inside)==[]
    known[:]=True;inside[2]=False
    assert reappearance_windows(visible,known,inside)==[]


def test_category_macro_not_dominated_by_more_assets():
    r=stratified([('Tshirt',1.)]*20+[('Skirt',0.)],n=100)
    assert r['mean']==.5
    assert r['ci95']==[.5,.5]
    assert r['assets']==21


def test_boots_and_taptr_dispatch_to_actual_adapters():
    assert command('bootstapir',Path('/tmp/clip'),Path('/tmp/out'))[1:3]==['-m','tracking_benchmark.adapters.run_rgb_tracker']
    assert command('taptrv3',Path('/tmp/clip'),Path('/tmp/out'))[1:3]==['-m','tracking_benchmark.campaigns.vr_fair_taptr']


def test_official_scorer_matches_masked_reference_and_missing_failures():
    rng=np.random.default_rng(3)
    ref=rng.uniform(0,100,(17,5,2));visible=rng.random((17,5))>.3
    pl=rng.random((17,5))>.2;vl=rng.random((17,5))>.25
    pred=ref+rng.normal(0,3,ref.shape);pred[4,2]=np.nan
    pv=rng.random((17,5))>.4;q=np.c_[np.arange(5),ref[np.arange(5),np.arange(5)]]
    gt=dict(tracks=ref,visible=visible,position_labeled=pl,visibility_labeled=vl)
    official=official_score(gt,dict(tracks=pred,visible=pv),q,[256,256])
    local=evaluate(ref,visible,pred,pv,q[:,0],256,256,pl,vl)
    for a,b in [('delta_avg','average_pts_within_thresh'),('average_jaccard','average_jaccard'),('occlusion_accuracy','occlusion_accuracy')]:
        np.testing.assert_allclose(local[a],official[b],rtol=1e-12)
    assert official['excluded_unknown_postquery_samples']>0


def test_official_complete_arrays_and_masked_path_agree_when_excluding_only_query():
    ref=np.zeros((5,2,2));visible=np.ones((5,2),bool);visible[3,1]=False
    pred=ref.copy();pred[2,0]=[4,0] # strict threshold: exactly4 is incorrect at4.
    gt=dict(tracks=ref,visible=visible,position_labeled=np.ones((5,2),bool),visibility_labeled=np.ones((5,2),bool))
    p=dict(tracks=pred,visible=np.ones((5,2),bool));q=np.zeros((2,3))
    direct=official_score(gt,p,q,[256,256]);gt['visibility_labeled'][0]=False
    packed=official_score(gt,p,q,[256,256])
    for key in ['average_jaccard','average_pts_within_thresh','occlusion_accuracy','pts_within_4']:
        assert direct[key]==packed[key]


def test_visual_selection_favors_representative_order_over_extreme_gap():
    overall=np.linspace(.3,.8,6)
    summary=[dict(model=m,conditions={'uniform':{'delta_avg':{'mean':float(x)}}}) for m,x in zip(MODELS,overall)]
    candidates={'representative':overall,'extreme':np.linspace(0,1,6),'reversed':overall[::-1]}
    rows=[dict(group=g,condition='uniform',model=m,metrics={'delta_avg':float(x)})
          for g,values in candidates.items() for m,x in zip(MODELS,values)]
    selected=select_example(rows,summary,list(candidates))
    assert selected['selected']['group']=='representative'
    assert not selected['fallback']


def test_interrupted_member_is_not_reused_even_when_file_exists(tmp_path):
    import zlib
    p=tmp_path/'chunk';value=b'verified geometry chunk'
    entry={'size':len(value),'crc32':zlib.crc32(value)}
    p.write_bytes(value[:8]);assert not verified_member(p,entry)
    p.write_bytes(b'x'*len(value));assert not verified_member(p,entry)
    p.write_bytes(value);assert verified_member(p,entry)


def test_model_lock_prevents_two_workers_from_entering_same_queue(tmp_path):
    import fcntl
    locks=tmp_path/'worker_locks';locks.mkdir()
    with (locks/'alltracker.lock').open('w') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert run_worker(tmp_path,'alltracker',3,exit_if_idle=True,skip_if_locked=True)==75
        assert not (tmp_path/'workers/alltracker.json').exists()
    assert run_worker(tmp_path,'alltracker',3,exit_if_idle=True,skip_if_locked=True)==0
