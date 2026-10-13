"""Protect event identity gates, source timelines and evaluation denominators."""
import copy
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from event_diagnostics import SCHEMA, transitions, select_candidates, position_metrics, validate_review
from run_event_oracle import eligible_events
import run_event_oracle as oracle
from event_diagnostics import sha, write_json, pack_fingerprint


def row(t, state='visible', pid='p0', x=1, y=2):
    return dict(frame_id=t, point_id=pid, state=state, x=x, y=y,
                position_labeled=str(state == 'visible').lower(),
                visibility_labeled=str(state != 'ambiguous').lower())


def fixture(total=150):
    e = dict(event_id='wipe_e1', kind='reappearance_candidate', point_id='p0',
             anchor_min=110, anchor_max=125, total_frames=total, working_wh=[256, 256],
             source_frames={str(t): t + 250 for t in range(100, total)})
    pack = dict(schema=SCHEMA, pack_id='pack', manifest_sha256='manifest', events=[e])
    pack['pack_id'] = pack_fingerprint(pack)
    labels = [dict(frame_id=t, source_frame_id=t + 250, state='visible', x=1., y=2.)
              for t in range(120, min(total, 137))]
    item = dict(event_id='wipe_e1', confirmed=True, identity_definition='surface_side',
                first_reappearance_confirmed=True, anchor=120, labels=labels)
    review = dict(schema=SCHEMA, pack_id=pack['pack_id'], manifest_sha256='manifest', reviewer='test-human', events=[item])
    return pack, review


def test_unknown_breaks_hidden_to_visible_transition():
    rows = [row(1, 'occluded'), row(2, 'ambiguous'), row(3), row(4, 'occluded'), row(5)]
    assert [e['anchor'] for e in transitions(rows)] == [5]


def test_selection_uses_only_reference_and_prefers_full_followup():
    rows = [row(3, 'occluded'), row(6), row(20, 'occluded'), row(23), row(95, 'occluded'), row(98)]
    qs = [dict(point_id='p0', frame_id=0, x=1, y=2)]
    assert [e['anchor'] for e in select_candidates(rows, qs, 100)] == [6, 23]


def test_controls_are_distinct_and_do_not_claim_occlusion():
    rows = [row(t, x=t) for t in (3, 6, 9, 12)]
    events = select_candidates(rows, [dict(point_id='p0', frame_id=0, x=1, y=2)], 100)
    assert len({e['anchor'] for e in events}) == 2
    assert all('control_candidate' in e['kind'] for e in events)


def test_hidden_predictions_score_positions_and_missing_stays_in_denominator():
    tracks = np.array([[1., 2.], [np.nan, np.nan], [99, 99]])
    metrics = position_metrics(tracks, np.array([False, True, True]),
                               [row(0), row(1), row(2, 'ambiguous')], [256, 256])
    assert metrics['position_count'] == 2 and metrics['pck']['1'] == .5
    assert metrics['missing_rate'] == .5 and metrics['false_hidden_count'] == 1


def test_review_preserves_prepared_and_source_frames():
    pack, review = fixture()
    assert len(validate_review(pack, review)) == 1
    review['events'][0]['labels'][0]['source_frame_id'] = 120
    with pytest.raises(ValueError, match='source mapping'):
        validate_review(pack, review)


@pytest.mark.parametrize('change', ['identity', 'missing', 'ambiguous_anchor', 'first', 'stale', 'duplicate'])
def test_invalid_review_blocks_oracle(change):
    pack, review = fixture()
    item = review['events'][0]
    if change == 'identity': item['identity_definition'] = ''
    if change == 'missing': item['labels'].pop()
    if change == 'ambiguous_anchor': item['labels'][0].update(state='ambiguous', x=None, y=None)
    if change == 'first': item['first_reappearance_confirmed'] = False
    if change == 'stale': review['pack_id'] = 'stale'
    if change == 'duplicate': review['events'].append(copy.deepcopy(item))
    with pytest.raises(ValueError):
        eligible_events(pack, review)


def test_unconfirmed_and_semantic_landmarks_never_launch_oracle():
    pack, review = fixture()
    review['events'][0]['confirmed'] = False
    with pytest.raises(ValueError, match='No human-confirmed'):
        eligible_events(pack, review)
    review['events'][0].update(confirmed=True, identity_definition='semantic_landmark')
    with pytest.raises(ValueError, match='No human-confirmed'):
        eligible_events(pack, review)


def test_short_tail_requires_actual_dense_length():
    pack, review = fixture(total=126)
    accepted = eligible_events(pack, review)
    assert len(accepted[0]['adjudication']['labels']) == 6
    # Runner/scorer excludes the reviewed anchor, leaving five actual frames.
    assert [r['frame_id'] for r in accepted[0]['adjudication']['labels'][1:]] == list(range(121, 126))


@pytest.mark.parametrize("horizon", ["reviewed", "clip_end"])
def test_oracle_prepare_and_score_preserve_absolute_timeline(tmp_path, monkeypatch, horizon):
    """CPU synthetic integration; no reviewed data or real model output created."""
    monkeypatch.setattr(oracle, 'ROOT', tmp_path)
    monkeypatch.setattr(oracle.subprocess, 'check_output', lambda *a, **k: 'synthetic-test-commit\n')
    (tmp_path / 'scripts').mkdir()
    (tmp_path / 'scripts/run_rgb_tracker.py').write_text('# synthetic adapter')
    pack, review = fixture()
    prepared = tmp_path / 'prepared'
    prepared.mkdir()
    (tmp_path / 'source.bin').write_bytes(b'synthetic video')
    (tmp_path / 'v0.csv').write_text('synthetic reference')
    (prepared / 'frame_mapping.csv').write_text('synthetic mapping')
    write_json(prepared / 'metadata.json', {'source_path': 'source.bin'})
    query = dict(point_id='p0', frame_id=102, x=1., y=2., clip_id='wipe', protocol_id='test', source_sha256=sha(tmp_path / 'source.bin'))
    write_json(tmp_path / 'queries.json', [query])
    spec = dict(prepared='prepared', reference='v0.csv', queries='queries.json')
    manifest = dict(clips={'wipe': spec}, methods=[])
    for model in oracle.MODELS:
        baseline = tmp_path / model
        baseline.mkdir()
        np.savez(baseline / 'predictions.npz', point_ids=['p0'], tracks=np.tile([1., 2.], (150, 1, 1)),
                 visible=np.zeros((150, 1), bool))
        write_json(baseline / 'run.json', {'checkpoint_sha256': 'same'})
        manifest['methods'].append(dict(id=model, runs={'wipe': {'path': model}}))
    write_json(tmp_path / 'manifest.json', manifest)
    pack.update(manifest='manifest.json', manifest_sha256=sha(tmp_path / 'manifest.json'))
    e = pack['events'][0]
    e.update(clip='wipe', query=query, prepared='prepared',
             source_sha256=sha(tmp_path / 'source.bin'), reference_sha256=sha(tmp_path / 'v0.csv'),
             query_sha256=sha(tmp_path / 'queries.json'), metadata_sha256=sha(prepared / 'metadata.json'),
             frame_mapping_sha256=sha(prepared / 'frame_mapping.csv'))
    review['manifest_sha256'] = pack['manifest_sha256']
    pack['pack_id'] = pack_fingerprint(pack)
    review['pack_id'] = pack['pack_id']
    pack_path, review_path = tmp_path / 'pack.json', tmp_path / 'review.json'
    write_json(pack_path, pack)
    write_json(review_path, review)
    campaign = oracle.prepare(pack_path, review_path, tmp_path / 'output', horizon=horizon)
    assert len(campaign['jobs']) == 2
    for job in campaign['jobs']:
        length = 150 if horizon == 'clip_end' else 137
        assert job['command'][-1] == str(length)
        assert job['labels'][0]['frame_id'] == 121
        folder = Path(job['output'])
        folder.mkdir()
        tracks = np.tile([1., 2.], (length, 1, 1))
        tracks[:120] = np.nan
        tracks[120] = 999  # Deliberately wrong anchor output must not affect score.
        tracks[121] = np.nan
        np.savez(folder / 'predictions.npz', point_ids=['p0'], queries=[[120, 1., 2.]],
                 tracks=tracks, visible=np.zeros((length, 1), bool))
        write_json(folder / 'run.json', dict(oracle=True, checkpoint_sha256='same', review_sha256=campaign['review_sha256']))
        job['status'] = 'completed'
    path = tmp_path / 'output/campaign.json'
    write_json(path, campaign)
    result = oracle.score(path)
    for r in result['results']:
        assert r['baseline']['pck']['1'] == 1
        assert r['oracle_requery']['position_count'] == 16
        assert r['oracle_requery']['pck']['1'] == 15 / 16
    if horizon == 'clip_end':
        import score_event_horizon as long_score
        monkeypatch.setattr(long_score, 'ROOT', tmp_path)
        # Independent sparse tail: one moving visible point, one ambiguous, one hidden.
        (tmp_path / 'v0.csv').write_text(
            'frame_id,source_frame_id,point_id,state,x,y,position_labeled,visibility_labeled\n'
            '140,390,p0,visible,10,2,true,true\n'
            '145,395,p0,ambiguous,,,false,false\n'
            '149,399,p0,occluded,,,false,true\n')
        (prepared / 'frame_mapping.csv').write_text(
            'frame_id,source_time_sec\n' + ''.join(f'{t},{t/30}\n' for t in range(150)))
        e['reference_sha256'] = sha(tmp_path / 'v0.csv')
        e['frame_mapping_sha256'] = sha(prepared / 'frame_mapping.csv')
        pack['pack_id'] = pack_fingerprint(pack)
        review['pack_id'] = pack['pack_id']
        write_json(pack_path, pack)
        write_json(review_path, review)
        campaign.update(pack_sha256=sha(pack_path), review_sha256=sha(review_path))
        for job in campaign['jobs']:
            rp = Path(job['output']) / 'run.json'
            meta = json.loads(rp.read_text())
            meta['review_sha256'] = campaign['review_sha256']
            write_json(rp, meta)
        write_json(path, campaign)
        extended = long_score.score_horizon(path)
        for result in extended['results']:
            if result['segment'] == 'v0_later_all':
                assert result['ambiguous_count'] == 1
                for condition in result['conditions'].values():
                    assert condition['position_count'] == 1
                    assert condition['visibility_count'] == 2
                    assert condition['pck']['4'] == 0
                assert result['conditions']['anchor_hold']['false_visible_count'] == 1
            if result['segment'] == 'v0_later_displaced_ge16':
                assert result['conditions']['oracle_clip_end']['position_count'] == 0
    # A changed label file invalidates even otherwise complete output.
    review['reviewer'] = 'changed'
    write_json(review_path, review)
    with pytest.raises(ValueError, match='review changed'):
        oracle.score(path)
