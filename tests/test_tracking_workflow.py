"""Portable workflow contracts, including failures independent of model inference."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tracking_benchmark import cli as tracking
from tracking_benchmark.core.event_diagnostics import write_json
from tracking_benchmark.data.public_gt_ray_visibility import exact_visibility


def clip_fixture(path):
    path.mkdir()
    meta = dict(clip_id=path.name, protocol_id='test', source_sha256='source',
                dataset='synthetic', source_group='scene1', working_wh=[16, 16],
                source_frame_ids=[0, 2, 4], visibility_kind='synthetic complete')
    q = [dict(point_id='7', frame_id=0, x=4., y=4.,
              **{k: meta[k] for k in ['clip_id', 'protocol_id', 'source_sha256']})]
    write_json(path / 'metadata.json', meta)
    write_json(path / 'queries.json', q)
    np.save(path / 'rgb.npy', np.zeros((3, 16, 16, 3), np.uint8))
    np.savez(path / 'gt.npz', tracks=np.full((3, 1, 2), 4.), visible=np.ones((3, 1), bool),
             position_labeled=np.ones((3, 1), bool), visibility_labeled=np.ones((3, 1), bool),
             point_ids=np.array(['7']))
    return meta, q


def test_validate_rejects_changed_identity(tmp_path):
    clip = tmp_path / 'clip'
    clip_fixture(clip)
    tracking.validate_clip(clip, require_gt=True)
    q = json.loads((clip / 'queries.json').read_text())
    q[0]['source_sha256'] = 'different source'
    write_json(clip / 'queries.json', q)
    with pytest.raises(ValueError, match='provenance mismatch'):
        tracking.validate_clip(clip)


def test_dry_run_rejects_source_leakage(tmp_path):
    from argparse import Namespace
    clip_fixture(tmp_path / 'one')
    clip_fixture(tmp_path / 'two')
    plan = tmp_path / 'plan.json'
    write_json(plan, dict(models=['cotracker3_online'], clips=[
        dict(path=str(tmp_path / name), dataset='synthetic', source_group='scene1', split=split)
        for name, split in [('one', 'dev'), ('two', 'heldout')]]))
    with pytest.raises(ValueError, match='cannot cross'):
        tracking.benchmark(Namespace(plan=plan, output=tracking.ROOT / 'results/test', dry_run=True))


def test_eval_without_external_models_keeps_hidden_position_failures(tmp_path):
    from argparse import Namespace
    clip = tmp_path / 'clip'
    _, q = clip_fixture(clip)
    folder = tmp_path / 'run'
    folder.mkdir()
    tracks = np.full((3, 1, 2), 4.)
    tracks[2] = np.nan
    np.savez(folder / 'predictions.npz', tracks=tracks, visible=np.zeros((3, 1), bool),
             queries=np.array([[0, 4, 4]]), point_ids=np.array(['7']))
    write_json(folder / 'run.json', dict(model='synthetic'))
    plan = tmp_path / 'plan.json'
    write_json(plan, dict(clips=[dict(path=str(clip))]))
    campaign = tmp_path / 'campaign.json'
    write_json(campaign, dict(plan=str(plan), jobs=[dict(status='completed', clip='clip',
               output=str(folder), dataset='synthetic', model='synthetic', split='dev', source_group='scene1')]))
    tracking.evaluate_campaign(Namespace(campaign=campaign, output=tmp_path / 'eval', ajrd=False, overlays=False))
    metrics = json.loads((tmp_path / 'eval/metrics.json').read_text())['rows'][0]['metrics']
    assert metrics['pck']['4'] == .5
    assert metrics['missing_rate'] == .5
    assert metrics['pred_visible_recall'] == 0
    assert 'AJ_RD' not in metrics


def test_one_command_raw_robotap_data_and_eval(tmp_path, monkeypatch):
    import pickle
    from argparse import Namespace
    # Exercise real data preparation in a child Python process; replace only GPU inference.
    source = tmp_path / 'robotap.pkl'
    with source.open('wb') as f:
        pickle.dump({'example': dict(video=np.zeros((4,16,16,3),np.uint8),
                    points=np.full((1,4,2),.25), occluded=np.zeros((1,4),bool))},f)
    original_root = tracking.ROOT
    monkeypatch.setattr(tracking, 'ROOT', tmp_path)
    # Keep subprocess source/module resolution at the real checkout.
    def prepare(name, *args):
        import subprocess
        subprocess.run([sys.executable,'-m','tracking_benchmark.data.public_gt_data',
                        *map(str,args)], cwd=original_root,check=True)
    monkeypatch.setattr(tracking, 'run_script', prepare)
    def fake_inference(args):
        plan=json.loads(args.plan.read_text());clip=Path(plan['clips'][0]['path'])
        args.output.mkdir(parents=True);folder=args.output/'prediction';folder.mkdir()
        gt=np.load(clip/'gt.npz');q=json.loads((clip/'queries.json').read_text())
        np.savez(folder/'predictions.npz',tracks=gt['tracks'],visible=gt['visible'],
                 queries=np.array([[v['frame_id'],v['x'],v['y']] for v in q]),point_ids=gt['point_ids'])
        write_json(folder/'run.json',dict(model='synthetic'))
        write_json(args.output/'campaign.json',dict(plan=str(args.plan),jobs=[dict(
          status='completed',clip=clip.name,output=str(folder),dataset='RoboTAP',
          model='synthetic',split='dev',source_group='example')]))
    monkeypatch.setattr(tracking,'benchmark',fake_inference)
    tracking.run_pipeline(Namespace(plan=None,clip=None,source=source,dataset='robotap',
       names=['example'],scene=None,group=None,model='cotracker3_online',
       output=tmp_path/'complete',dry_run=False,ajrd=False,overlays=False))
    result=json.loads((tmp_path/'complete/evaluation/metrics.json').read_text())
    assert result['rows'][0]['metrics']['pck']['4']==1
    assert (tmp_path/'complete/plan.json').exists()



def shared_artifact_project(tmp_path):
    root = tmp_path / 'repo'
    shared = tmp_path / 'shared'
    root.mkdir()
    shared.mkdir()
    for name in ('data', 'checkpoints', 'results', 'annotations'):
        (shared / name).mkdir()
        (root / name).symlink_to(shared / name, target_is_directory=True)
    return root, shared


@pytest.mark.parametrize('name', ['data', 'checkpoints', 'results', 'annotations'])
def test_shared_artifact_paths_keep_repository_ids(tmp_path, name):
    from tracking_benchmark import repository_relative_path
    root, shared = shared_artifact_project(tmp_path)
    expected = Path(name) / 'new-artifact'
    assert repository_relative_path(root / expected, root) == expected
    assert repository_relative_path(shared / expected, root) == expected


@pytest.mark.parametrize('entrypoint', ['benchmark', 'run_pipeline'])
def test_dry_run_accepts_shared_results_without_inference(tmp_path, monkeypatch, capsys, entrypoint):
    from argparse import Namespace
    root, shared = shared_artifact_project(tmp_path)
    clip = root / 'data' / 'clip'
    clip_fixture(clip)
    monkeypatch.setattr(tracking, 'ROOT', root)
    output = root / 'results' / 'fresh-run'
    args = Namespace(plan=None, clip=clip, output=output,
                     model='cotracker3_online', dry_run=True)
    getattr(tracking, entrypoint)(args)
    result = json.loads(capsys.readouterr().out)
    assert Path(result['output']).is_relative_to(shared / 'results')
    assert not output.exists()


@pytest.mark.parametrize('escape', ['outside', 'nested_symlink', 'prefix_collision'])
def test_pipeline_rejects_unconfigured_external_outputs(tmp_path, monkeypatch, escape):
    from argparse import Namespace
    root, shared = shared_artifact_project(tmp_path)
    outside = tmp_path / 'outside'
    outside.mkdir()
    if escape == 'nested_symlink':
        (shared / 'results' / 'escape').symlink_to(outside, target_is_directory=True)
        output = root / 'results' / 'escape' / 'new'
    elif escape == 'prefix_collision':
        output = shared / 'results-other' / 'new'
    else:
        output = outside / 'new'
    monkeypatch.setattr(tracking, 'ROOT', root)
    with pytest.raises(ValueError, match='outside'):
        tracking.run_pipeline(Namespace(output=output))



def test_repository_path_checks_symlink_parent_before_normalizing(tmp_path):
    from tracking_benchmark import repository_relative_path
    root, shared = shared_artifact_project(tmp_path)
    with pytest.raises(ValueError, match='outside'):
        repository_relative_path(root / 'results' / '..' / 'unconfigured', root)
    assert repository_relative_path(root / 'results' / '..' / 'data' / 'clip', root) == Path('data/clip')
