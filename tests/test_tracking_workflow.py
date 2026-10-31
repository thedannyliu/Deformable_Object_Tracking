"""Portable workflow contracts, including failures independent of model inference."""
import json
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
import tracking
from event_diagnostics import write_json
from public_gt_ray_visibility import exact_visibility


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
