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


def test_recovery_censors_at_gt_disappearance_instead_of_inventing_failure():
    from evaluate_public_gt import recovery_stats
    error=np.array([99,99,0,0,99],float);pred_visible=np.ones(5,bool);gt_visible=np.array([1,1,1,1,0],bool);known=np.ones(5,bool)
    r=recovery_stats(error,pred_visible,gt_visible,known,1)
    assert r['delay_exported_frames']==1 and r['consecutive_correct_visible_frames']==2 and r['censored_at_gt_visibility_boundary']
    gt_visible[-1]=True;r=recovery_stats(error,pred_visible,gt_visible,known,1);assert not r['censored_at_gt_visibility_boundary']
    r=recovery_stats(np.ones(5)*99,pred_visible,gt_visible,known,1);assert r['delay_exported_frames'] is None


def test_ray_visibility_distinguishes_thin_hidden_layer_and_coplanar_ambiguity():
    from public_gt_ray_visibility import exact_visibility
    front=np.array([[-.5,-.5,1],[.5,-.5,1],[0,.5,1]],float);back=front*1.0005;v=np.vstack([front,back]);f=np.array([[0,1,2],[3,4,5]]);k=np.array([[20,0,16],[0,20,16],[0,0,1.]])
    visible,known,gap=exact_visibility(v,f,k,[0,3],[32,32]);assert visible[0] and known[0] and not visible[1] and known[1]
    v[3:]=front;visible,known,_=exact_visibility(v,f,k,[0,3],[32,32]);assert not known.any() and not visible.any()


def test_canonical_duplicate_vertices_are_not_false_material_occlusion():
    from public_gt_ray_visibility import exact_visibility
    front=np.array([[-.5,-.5,1],[.5,-.5,1],[0,.5,1]],float);v=np.vstack([front,front]);f=np.array([[0,1,2],[3,4,5]]);k=np.array([[20,0,16],[0,20,16],[0,0,1.]])
    visible,known,_=exact_visibility(v,f,k,[0,3],[32,32],material_classes=np.array([0,1,2,0,1,2]));assert known.all() and visible.all()


def test_one_source_bootstrap_does_not_claim_zero_uncertainty():
    from evaluate_public_gt import bootstrap
    b=bootstrap([.7],family=12);assert b['mean']==.7 and b['ci95'] is None and b['familywise_ci'] is None


def test_reference_material_equivalence_does_not_merge_distinct_motions():
    from public_gt_ray_visibility import material_equivalence
    canonical=np.zeros((3,3));poses=np.zeros((2,3,3));poses[1,2,0]=1
    classes,_=material_equivalence(canonical,poses);assert classes[0]==classes[1] and classes[0]!=classes[2]


def test_primary_source_merge_replaces_old_vr_without_counting_asset_twice(tmp_path,monkeypatch):
    import finalize_primary_public_gt as final
    monkeypatch.setattr(final,'ROOT',tmp_path)
    paths=[]
    for label,specs in [('old',[dict(path='data/dot',dataset='DOT',source_group='C11'),dict(path='data/vr_old',dataset='VR-Folding-rendered',source_group='asset1')]),('new',[dict(path='data/vr_new',dataset='VR-Folding-rendered-material-ray-v2',source_group='asset1')])]:
        folder=tmp_path/label;folder.mkdir();plan=folder/'plan.json'
        write_json(plan,dict(models=['tapnextpp'],clips=specs))
        path=folder/'campaign.json';write_json(path,dict(plan=str(plan),jobs=[dict(clip=Path(s['path']).name,model='tapnextpp',status='completed',output='results/'+label+'/'+Path(s['path']).name) for s in specs]));paths.append(path)
    result=read_json(final.merge_campaigns(paths,tmp_path/'merged'))
    assert {j['clip'] for j in result['jobs']}=={'dot','vr_new'}
    specs=read_json(result['plan'])['clips']
    assert [s['source_group'] for s in specs].count('asset1')==1
    assert all(j['parent_campaign_sha256'] for j in result['jobs'])


def test_reappearance_candidate_ceiling_counts_missing_and_hidden_separately(tmp_path,monkeypatch):
    import public_gt_recovery_candidates as module
    monkeypatch.setattr(module,'ROOT',tmp_path)
    clip=tmp_path/'clip';clip.mkdir();visible=np.ones((9,2),bool);visible[1:4]=False
    np.savez(clip/'gt.npz',tracks=np.zeros((9,2,2)),visible=visible,visibility_labeled=np.ones_like(visible),position_labeled=np.ones_like(visible),point_ids=np.array(['0','1']))
    write_json(clip/'metadata.json',dict(working_wh=[256,256],dataset='synthetic',source_group='source1'))
    plan=tmp_path/'plan.json';write_json(plan,dict(clips=[dict(path=str(clip),split='heldout')]))
    models=['a','b','c','d'];jobs=[]
    for m in models:
        out=tmp_path/m;out.mkdir();pred=np.zeros((9,2,2));pred[:,1]=np.nan
        np.savez(out/'predictions.npz',tracks=pred,visible=np.zeros_like(visible),point_ids=np.array(['0','1']),queries=np.zeros((2,3)))
        jobs.append(dict(clip=clip.name,model=m,status='completed',output=str(out)))
    campaign=tmp_path/'campaign.json';write_json(campaign,dict(plan=str(plan),jobs=jobs))
    module.diagnostic(campaign,tmp_path/'report',models)
    result=read_json(tmp_path/'report/recovery_candidate_ceiling.json');a,b=result['rows'][0]['events']
    assert a['5']['candidate_union_pck4']==1 and a['5']['candidate_union_correct_visible4']==0
    assert b['5']['all_candidates_fail_count']==5 and b['5']['candidate_union_pck4']==0
    assert result['summary'][0]['candidate_union_pck4']['ci95'] is None


def test_material_texture_replays_zero_amplitude_and_moves_with_material():
    k=np.array([[20,0,16],[0,20,16],[0,0,1.]])
    v=np.array([[-.5,-.5,1],[.5,-.5,1],[0,.5,1]],float);faces=np.array([[0,1,2]]);material=np.array([[0,0,0],[1,0,0],[.5,1,0]]);colors=np.array([[75,120,185]],np.uint8)
    d,plain,uv=raster(v,faces,k,[32,32],colors)
    d0,plain0,uv0=raster(v,faces,k,[32,32],colors,material_coordinates=material,texture_amplitude=0)
    np.testing.assert_array_equal(plain,plain0);np.testing.assert_array_equal(d,d0);np.testing.assert_array_equal(uv,uv0)
    _,texture,_=raster(v,faces,k,[32,32],colors,material_coordinates=material,texture_amplitude=64)
    moved=v.copy();moved[:,0]+=.1
    _,after,_=raster(moved,faces,k,[32,32],colors,material_coordinates=material,texture_amplitude=64)
    np.testing.assert_array_equal(texture[12,16],after[12,18])
    assert np.any(texture!=plain)


def test_repeated_updates_map_to_original_observations_without_interpolation():
    from prepare_material_cue_controls import held_indices
    original=np.array([10,20,40]);repeated=np.repeat(original,3)
    np.testing.assert_array_equal(repeated[held_indices(3,3)],original)
    np.testing.assert_array_equal(repeated[held_indices(3,3,False)],original)
    assert held_indices(3,3).tolist()==[2,5,8]
