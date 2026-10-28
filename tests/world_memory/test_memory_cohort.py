import csv
import json

import pytest

from scripts.world_memory.core import sha256, write_json
from scripts.world_memory.memory_cohort import OPERATIONS, WINDOWS, resolve_case, source_grid


SOURCE = dict(kind='rigid', regime='moving', seed=20001, split='test', output='/fixed/source')
MODEL = 'a' * 64
MEMORY = 'b' * 64


def case(folder, *, value=.3):
    folder.mkdir()
    rows = [dict(kind='rigid', method='slots', training_seed=1, regime='moving',
                 physical_seed=20001, source_id='rigid/moving/20001', split='test',
                 length=18, window=window, epe_normalized_clipped=value, coverage=1.,
                 pck05=0., rgb_mse=.2, object_iou=.4,
                 epe_visible_clean=None, visibility_accuracy=None)
            for window in sorted(WINDOWS | {'masked'})]
    write_json(folder / 'scores.json', dict(source=SOURCE, length=18, rows=rows,
                                           native_operation_counts=OPERATIONS, memory_updates=96))
    # A metadata receipt does not certify or parse the prediction bytes.
    (folder / 'predictions.npz').write_bytes(b'not-a-numerically-validated-array')
    seal(folder)
    return folder


def seal(folder):
    write_json(folder / 'completion.json', dict(status='completed', model_sha256=MODEL,
        memory_sha256=MEMORY, artifacts={name: sha256(folder / name)
                                      for name in ['scores.json', 'predictions.npz']}))


def resolve(paths):
    return resolve_case(paths, SOURCE, 1, 'slots', 18, MODEL, MEMORY)


def test_resumed_symlink_is_one_case_and_partial_attempt_is_not_a_result(tmp_path):
    original = case(tmp_path / 'original')
    alias = tmp_path / 'alias'
    alias.symlink_to(original, target_is_directory=True)
    partial = tmp_path / 'partial'
    partial.mkdir()
    result = resolve([original, alias, partial])
    assert len(result['aliases']) == 2
    assert result['selected']['path'] == str(original)
    assert result['partial_directories'] == [str(partial)]
    assert resolve([partial])['selected'] is None


def test_conflicting_completed_attempt_cannot_silently_replace_old_result(tmp_path):
    original = case(tmp_path / 'original')
    conflict = case(tmp_path / 'conflict', value=.2)
    with pytest.raises(ValueError, match='Conflicting completed copies'):
        resolve([original, conflict])


def test_score_tampering_and_missing_prediction_fail_metadata_validation(tmp_path):
    folder = case(tmp_path / 'case')
    score = folder / 'scores.json'
    score.write_text(score.read_text() + '\n')
    with pytest.raises(ValueError, match='Score hash mismatch'):
        resolve([folder])
    seal(folder)
    (folder / 'predictions.npz').unlink()
    with pytest.raises(ValueError, match='Missing prediction artifact'):
        resolve([folder])


@pytest.mark.parametrize('mutation', ['source', 'operations', 'duplicate_window', 'seed'])
def test_rehashed_wrong_identity_or_incomplete_execution_is_still_rejected(tmp_path, mutation):
    folder = case(tmp_path / 'case')
    path = folder / 'scores.json'
    score = json.loads(path.read_text())
    if mutation == 'source':
        score['source']['seed'] += 1
    elif mutation == 'operations':
        score['native_operation_counts']['attention'] = 0
    elif mutation == 'duplicate_window':
        score['rows'][1]['window'] = score['rows'][0]['window']
    else:
        score['rows'][0]['training_seed'] = 2
    write_json(path, score)
    seal(folder)
    with pytest.raises(ValueError):
        resolve([folder])


def test_same_physical_seed_in_two_regimes_is_not_two_independent_sources():
    sources = [dict(SOURCE, seed=i) for i in range(100)]
    assert len(source_grid(dict(sources=sources), 'rigid', 'test')) == 100
    sources[-1] = dict(sources[0], regime='contact')
    with pytest.raises(ValueError, match='100 unique'):
        source_grid(dict(sources=sources), 'rigid', 'test')


def test_fixed_grid_counts_alias_once_and_keeps_metadata_separate_from_numerical_validation(tmp_path, monkeypatch):
    from scripts.world_memory import memory_cohort

    monkeypatch.setattr(memory_cohort, 'ROOT', tmp_path)
    monkeypatch.setattr(memory_cohort, 'code_version', lambda: {'test_fixture': True})
    config = dict(output='legacy', memory_methods=['ff', 'gru', 'slots'],
                  test_lengths=[0, 4, 5, 9, 10, 18, 20, 36, 40], cohorts={})
    for kind in ['rigid', 'rope']:
        sources = [dict(SOURCE, kind=kind, seed=offset + i, split=split)
                   for split, offset in [('train', 0), ('val', 10000), ('test', 20000)]
                   for i in range(100)]
        manifest = tmp_path / f'{kind}.json'
        write_json(manifest, dict(sources=sources))
        config['cohorts'][kind] = dict(dataset_manifest=manifest.name, training_manifest='training/manifest.json')
        for seed in range(3):
            checkpoint = tmp_path / 'training' / kind / f'seed{seed}/occlusion/attempt01/final.ckpt'
            checkpoint.parent.mkdir(parents=True)
            checkpoint.write_bytes(b'fixture backbone')
            write_json(checkpoint.parent / 'status.json', dict(status='completed', steps=3000,
                                                              checkpoint_sha256=sha256(checkpoint)))
            for method in ['ff', 'gru', 'slots']:
                folder = tmp_path / 'legacy/e6/models' / kind / f'seed{seed}' / method
                folder.mkdir(parents=True)
                (folder / 'memory.pt').write_bytes(b'fixture memory')
                write_json(folder / 'status.json', dict(status='completed', steps=2000,
                                                       checkpoint_sha256=sha256(folder / 'memory.pt')))
    monkeypatch.setitem(globals(), 'MODEL', sha256(checkpoint))
    monkeypatch.setitem(globals(), 'MEMORY', sha256(folder / 'memory.pt'))
    old = tmp_path / 'old_forecasts'
    recovery = tmp_path / 'recovery_forecasts'
    rel = 'rigid/seed1/slots/test/moving/seed20001/L18'
    original = old / rel
    original.parent.mkdir(parents=True)
    case(original)
    alias = recovery / rel
    alias.parent.mkdir(parents=True)
    alias.symlink_to(original, target_is_directory=True)
    config_path = tmp_path / 'config.json'
    write_json(config_path, config)
    output = tmp_path / 'inventory'
    result = memory_cohort.inventory(config_path, [old, recovery], output)
    assert result['expected_cases'] == 19800
    assert result['present_unique_cases'] == 1
    assert result['missing_cases'] == 19799
    assert result['identical_alias_copies_excluded'] == 1
    assert result['status'] == 'incomplete'
    assert result['raw_prediction_array_hashes_rechecked'] == 0
    assert result['numerical_scores_recomputed'] == 0
    assert not result['hypothesis_results_computed']
    with (output / 'cases.csv').open() as stream:
        assert len(list(csv.DictReader(stream))) == 1
    with pytest.raises(FileExistsError):
        memory_cohort.inventory(config_path, [old, recovery], output)
