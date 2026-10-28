"""Inventory fixed E6 cases across immutable caches without inflating coverage.

This is metadata validation only. It neither certifies prediction arrays nor
computes a hypothesis result; independent numerical readback remains required.
"""
from __future__ import annotations

import argparse
import csv
import math
from pathlib import Path
import re
import time

from .core import ROOT, code_version, read_json, runtime, sha256, write_json


WINDOWS = {
    'all32_95', 'early32_35', 'boundary36_40', 'late41_49',
    'fixed50_71', 'fixed72_95', 'first_unmasked5',
}
OPERATIONS = dict(encoder=32, dynamics=64, attention=704, decoder=192)


def resolve_case(candidates, source, seed, method, length, model_hash, memory_hash):
    """Accept identical aliases; reject conflicting completed attempts.

    In-progress directories without a completion receipt are not results. The
    prediction digest is recorded, but its bytes are NOT read by this function.
    """
    accepted = None
    fingerprint = None
    aliases = []
    partial = []
    for folder in map(Path, candidates):
        receipt = folder / 'completion.json'
        if not receipt.exists():
            if folder.exists():
                partial.append(str(folder))
            continue
        record = read_json(receipt)
        if (record.get('status') != 'completed'
                or record.get('model_sha256') != model_hash
                or record.get('memory_sha256') != memory_hash):
            raise ValueError(f'Checkpoint/completion mismatch: {folder}')
        artifacts = record.get('artifacts', {})
        if set(artifacts) != {'predictions.npz', 'scores.json'} or any(
                not isinstance(h, str) or not re.fullmatch('[0-9a-f]{64}', h)
                for h in artifacts.values()):
            raise ValueError(f'Invalid artifact receipt: {folder}')
        if sha256(folder / 'scores.json') != artifacts['scores.json']:
            raise ValueError(f'Score hash mismatch: {folder}')
        prediction = folder / 'predictions.npz'
        if not prediction.is_file() or prediction.stat().st_size == 0:
            raise ValueError(f'Missing prediction artifact: {folder}')
        identity = (model_hash, memory_hash, tuple(sorted(artifacts.items())))
        if fingerprint is not None and identity != fingerprint:
            raise ValueError(f'Conflicting completed copies: {aliases[0]} / {folder}')
        detail = read_json(folder / 'scores.json')
        if (detail['source'] != source or detail['length'] != length
                or detail['native_operation_counts'] != OPERATIONS
                or detail['memory_updates'] != 96):
            raise ValueError(f'Source/operations mismatch: {folder}')
        expected_windows = WINDOWS | ({'masked'} if length else set())
        rows = detail['rows']
        if len(rows) != len(expected_windows) or {r['window'] for r in rows} != expected_windows:
            raise ValueError(f'Incomplete/duplicate score windows: {folder}')
        for row in rows:
            expected = dict(kind=source['kind'], method=method, training_seed=seed,
                            regime=source['regime'], physical_seed=source['seed'],
                            source_id=f"{source['kind']}/{source['regime']}/{source['seed']}",
                            split=source['split'], length=length)
            if any(row.get(key) != value for key, value in expected.items()):
                raise ValueError(f'Score identity mismatch: {folder}')
            for key in ['epe_normalized_clipped', 'coverage', 'pck05', 'rgb_mse', 'object_iou']:
                value = row[key]
                if not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= 1:
                    raise ValueError(f'Invalid metric {key}: {folder}')
            for key in ['epe_visible_clean', 'visibility_accuracy']:
                value = row[key]
                if value is not None and (not isinstance(value, (int, float))
                                          or not math.isfinite(value) or not 0 <= value <= 1):
                    raise ValueError(f'Invalid conditional metric {key}: {folder}')
        fingerprint = identity
        aliases.append(str(folder))
        if accepted is None:
            accepted = dict(path=str(folder), completion_sha256=sha256(receipt),
                            score_sha256=artifacts['scores.json'],
                            prediction_sha256_declared=artifacts['predictions.npz'])
    return dict(selected=accepted, aliases=aliases, partial_directories=partial)


def source_grid(manifest, kind, split):
    sources = [s for s in manifest['sources'] if s['kind'] == kind and s['split'] == split]
    keys = [(s['regime'], s['seed']) for s in sources]
    # Physical seeds, not frames/methods/model seeds, identify independent units.
    if len(sources) != 100 or len(set(keys)) != 100 or len({s['seed'] for s in sources}) != 100:
        raise ValueError(f'Expected 100 unique {kind}/{split} physical sources')
    return sources


def inventory(config_path, forecast_roots, output):
    started = time.time()
    config_path = Path(config_path).resolve()
    config = read_json(config_path)
    roots = [Path(p).resolve() for p in forecast_roots]
    if not roots or len(set(roots)) != len(roots):
        raise ValueError('Provide distinct forecast roots')
    if set(config['memory_methods']) != {'ff', 'gru', 'slots'} or len(config['memory_methods']) != 3:
        raise ValueError('The E6 grid requires FF, GRU and slots')
    if config['test_lengths'] != [0, 4, 5, 9, 10, 18, 20, 36, 40]:
        raise ValueError('Test-length grid differs from the registered cohort')
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    inputs = {str(config_path): sha256(config_path)}
    def bind(path, expected=None):
        path = Path(path)
        if str(path) not in inputs:
            inputs[str(path)] = sha256(path)
        digest = inputs[str(path)]
        if expected is not None and digest != expected:
            raise ValueError(f'Input hash mismatch: {path}')
        return digest
    groups = []
    count = missing = alias_copies = partial_count = 0
    fields = ['kind', 'training_seed', 'method', 'split', 'regime', 'physical_seed', 'length',
              'path', 'completion_sha256', 'score_sha256', 'prediction_sha256_declared', 'aliases']
    try:
        with (output / 'cases.csv').open('w', newline='') as stream, (output / 'missing.csv').open('w', newline='') as absent:
            writer = csv.DictWriter(stream, fieldnames=fields, lineterminator='\n')
            missing_writer = csv.DictWriter(absent, fieldnames=fields[:7] + ['partial_directories'], lineterminator='\n')
            writer.writeheader()
            missing_writer.writeheader()
            for kind in ['rigid', 'rope']:
                setting = config['cohorts'][kind]
                manifest_path = ROOT / setting['dataset_manifest']
                manifest = read_json(manifest_path)
                bind(manifest_path)
                grids = {split: source_grid(manifest, kind, split) for split in ['val', 'test']}
                seeds = {split: {s['seed'] for s in manifest['sources'] if s['kind'] == kind and s['split'] == split}
                         for split in ['train', 'val', 'test']}
                if any(seeds[a] & seeds[b] for a, b in [('train', 'val'), ('train', 'test'), ('val', 'test')]):
                    raise ValueError(f'Overlapping physical-source splits: {kind}')
                for seed in range(3):
                    checkpoint = ROOT / Path(setting['training_manifest']).parent / kind / f'seed{seed}/occlusion/attempt01/final.ckpt'
                    status = read_json(checkpoint.parent / 'status.json')
                    bind(checkpoint.parent / 'status.json')
                    if status['status'] != 'completed' or status['steps'] != 3000:
                        raise ValueError(f'Incomplete backbone fit: {checkpoint}')
                    model_hash = bind(checkpoint, status['checkpoint_sha256'])
                    for method in config['memory_methods']:
                        fit = ROOT / config['output'] / 'e6/models' / kind / f'seed{seed}' / method
                        status = read_json(fit / 'status.json')
                        bind(fit / 'status.json')
                        if status['status'] != 'completed' or status['steps'] != 2000:
                            raise ValueError(f'Incomplete memory fit: {fit}')
                        memory_hash = bind(fit / 'memory.pt', status['checkpoint_sha256'])
                        group = dict(kind=kind, training_seed=seed, method=method, splits={})
                        for split, lengths in [('val', [0, 18]), ('test', config['test_lengths'])]:
                            present = 0
                            for source in grids[split]:
                                for length in lengths:
                                    key = dict(kind=kind, training_seed=seed, method=method, split=split,
                                               regime=source['regime'], physical_seed=source['seed'], length=length)
                                    rel = Path(kind) / f'seed{seed}' / method / split / source['regime'] / f'seed{source["seed"]}' / f'L{length}'
                                    result = resolve_case([p / rel for p in roots], source, seed, method,
                                                          length, model_hash, memory_hash)
                                    if result['selected'] is None:
                                        missing_writer.writerow({**key, 'partial_directories': len(result['partial_directories'])})
                                        missing += 1
                                    else:
                                        writer.writerow({**key, **result['selected'], 'aliases': len(result['aliases'])})
                                        present += 1
                                        count += 1
                                        alias_copies += len(result['aliases']) - 1
                                    partial_count += len(result['partial_directories'])
                            group['splits'][split] = dict(expected=100 * len(lengths), present=present)
                        groups.append(group)
                        print('INVENTORIED', kind, seed, method, group['splits'], flush=True)
        if count + missing != 19800:
            raise ValueError('Expected 19,800 unique registered cases')
        report = dict(status='metadata_complete_numeric_readback_required' if not missing else 'incomplete',
                      expected_cases=19800, present_unique_cases=count, missing_cases=missing,
                      identical_alias_copies_excluded=alias_copies, partial_directories=partial_count,
                      forecast_roots=[str(p) for p in roots], groups=groups, input_hashes=inputs,
                      artifacts={n: sha256(output / n) for n in ['cases.csv', 'missing.csv']},
                      raw_prediction_array_hashes_rechecked=0, numerical_scores_recomputed=0,
                      observation_started_unix=started,
                      hypothesis_results_computed=False, code=code_version(), **runtime(),
                      scope='Fixed-grid completion/score/source/checkpoint metadata inventory only; '
                            'producer files may grow during this sequential observation. '
                            'No array recertification, independent numerical readback or hypothesis result.')
        write_json(output / 'report.json', report)
        return report
    except Exception as error:
        write_json(output / 'FAILED.json', dict(status='failed', error=repr(error), cases_seen=count, **runtime()))
        raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', required=True)
    parser.add_argument('--forecast-root', action='append', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    report = inventory(args.config, args.forecast_root, args.output)
    print(report['status'], report['present_unique_cases'], '/', report['expected_cases'])


if __name__ == '__main__':
    main()
