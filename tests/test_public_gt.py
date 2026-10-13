"""Material identity, GT event selection, visibility and dataset grouping contracts."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from public_gt_data import trial_group,raster,geometry_visibility,select_spread
from public_gt_controls import events,build
from event_diagnostics import write_json,read_json


def test_same_trial_cameras_never_become_independent_sources():
    assert trial_group('gear_v2_11-basket_front_left_rgb_img-1')==trial_group('gear_v2_11-wrist_back_rgb_img-2')
    assert trial_group('plush2-robot0_camera0_rgb_img')==trial_group('plush2-robot0_camera3_rgb_img')


def test_unknown_gt_breaks_reappearance_event():
    v=np.array([1,0,0,0,1,1,1,1,1],bool);k=np.ones(len(v),bool)
    assert events(v,k)==[4]
    k[2]=False;assert events(v,k)==[]


def test_renderer_reports_occluded_back_layer_and_no_gt_switch():
    k=np.array([[20,0,16],[0,20,16],[0,0,1.]])
    vertices=np.array([[-.5,-.5,1],[.5,-.5,1],[0,.5,1],[-1,-1,2],[1,-1,2],[0,1,2],[0,0,2],[0,0,1]],float)
    d,_,uv=raster(vertices,np.array([[0,1,2],[3,4,5]]),k,[32,32])
    v,known,gap=geometry_visibility(vertices,uv,d,1.)
    assert v[-1] and known[-1] and not v[-2] and known[-2]
    assert gap[-2]>.9


def test_perturbation_preserves_original_gt_identity(tmp_path):
    source=tmp_path/'source';source.mkdir();out=tmp_path/'offset'
    write_json(source/'metadata.json',dict(working_wh=[256,256],clip_id='source',source_sha256='x'))
    write_json(source/'queries.json',[dict(point_id='7',frame_id=0,x=50.,y=50.,clip_id='source')]);np.save(source/'rgb.npy',np.zeros((3,256,256,3),np.uint8));np.savez(source/'gt.npz',tracks=np.array([[[50.,50.]],[[60,60]],[[80,80]]]),visible=np.ones((3,1),bool),visibility_labeled=np.ones((3,1),bool),position_labeled=np.ones((3,1),bool),point_ids=np.array(['7']))
    build(source,out,'perturb');assert read_json(out/'queries.json')[0]['x']==58
    np.testing.assert_array_equal(np.load(out/'gt.npz')['tracks'],np.load(source/'gt.npz')['tracks'])
    assert (out/'rgb.npy').is_symlink()


def test_initial_point_selection_is_spatial_and_never_uses_future_gt():
    uv=np.array([[0,0],[1,0],[100,100],[200,200]],float);ids=select_spread(uv,np.array([1,1,1,0],bool),2)
    assert ids.tolist()==[0,2]


def test_official_ajrd_excludes_unknown_visibility_and_counts_record_events():
    from evaluate_public_gt import official_ajrd
    visible=np.array([1,0,0,0,1,1,1,1,1],bool)[:,None]
    gt=dict(visibility_labeled=np.ones((9,1),bool),tracks=np.zeros((9,1,2)),visible=visible)
    pred=dict(tracks=np.zeros((9,1,2)),visible=visible)
    r=official_ajrd(gt,pred,[256,256]);assert r['eligible_record_events']==1 and r['values']['AJ_RD']==1
    gt['visibility_labeled'][2]=False;r=official_ajrd(gt,pred,[256,256]);assert r['point_count']==0 and r['values'] is None


def test_pair_evaluation_uses_same_post_anchor_and_retains_hidden_positions(tmp_path):
    from metrics import evaluate
    gt=np.zeros((6,1,2));gt[3:,0,0]=10;vis=np.ones((6,1),bool)
    base=gt.copy();base[3:,0,0]=50;oracle=gt.copy();oracle[:3]=1000
    q=np.array([2]);a=evaluate(gt,vis,base,np.zeros_like(vis),q,256,256);b=evaluate(gt,vis,oracle,vis,q,256,256)
    assert a['position_count']==b['position_count']==3
    assert a['pck']['4']==0 and b['pck']['4']==1


def test_candidate_union_never_excludes_hidden_positions_or_counts_missing_as_success():
    from public_gt_ensemble_diagnostic import coverage
    gt=np.zeros((3,1,2));p=np.full((4,3,1,2),np.nan);v=np.ones((3,1),bool);pv=np.zeros((4,3,1),bool)
    p[1,1,0]=[0,0]
    c=coverage(gt,v,v,p,pv,[256,256]);assert c['oracle_candidate_pck4']==.5 and c['oracle_candidate_correct_visible4']==0 and c['all_candidates_fail_count']==1
