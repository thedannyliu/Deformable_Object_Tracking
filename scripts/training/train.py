"""Collect endpoint proposals on Kubric with frozen trackers, then train the verifier."""
import argparse
from dataclasses import asdict, dataclass
import fcntl
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from calibration import reference_accepts
from tracking_benchmark.core.io import sha, write_json
from tracking_benchmark.core.geometry_bridge import resize_matrix, transform_uv
from tracking_benchmark.data.tapvid_davis import supports
from tracking_benchmark.recovery.controller import recover
from tracking_benchmark.recovery.dit_matching import EndpointCache
from tracking_benchmark.recovery import neighborhood_model, temporal_model
from tracking_benchmark.recovery.temporal_model import MAX_FRAMES, temporal_features
from tracking_benchmark.recovery.types import Predictions, RecoveryConfig
from tracking_benchmark.recovery.verification import neighborhood_features

HERE = Path(__file__).resolve().parent
EXTRACTOR = ROOT / 'scripts/extract_endpoints.py'
ALLTRACKER = ROOT / 'checkpoints/alltracker.pth'
DI_CHECKPOINTS = ROOT / 'external/DiTracker/checkpoint'
DIT = ROOT / '.venv-dit/bin/python'
SEED = 42
SIZE = (256, 256)
POOL_SIZE = 32


@dataclass
class PreparedClip:
    name: str
    rgb: np.ndarray
    queries: np.ndarray
    baseline: Predictions
    targets: list
    ground_truth: np.ndarray
    visible: np.ndarray
    start: int
    ids: np.ndarray


def load_kubric(folder, seed, frames, target_pool=POOL_SIZE):
    images = sorted((folder / 'frames').glob('*.png'))
    tracks = np.load(folder / (folder.name + '_trajs_2d.npy'), mmap_mode='r', allow_pickle=False)
    visible = np.load(folder / (folder.name + '_visibility.npy'), mmap_mode='r', allow_pickle=False)
    if (visible.ndim != 2 or visible.dtype != np.bool_ or tracks.shape != (*visible.shape, 2)
            or tracks.shape[1] != len(images) or not images
            or [int(image.stem) for image in images] != list(range(len(images)))):
        raise ValueError(f'{folder}: expected aligned [points, frames, 2] tracks, boolean visibility and numbered PNGs')
    length = min(frames, len(images))
    rng = np.random.default_rng([seed, int(folder.name)])
    start = int(rng.integers(len(images) - length + 1))
    with Image.open(images[start]) as image:
        transform = resize_matrix(image.size, SIZE)
    anchors = transform_uv(tracks[:, start], transform)
    eligible = np.flatnonzero(visible[:, start] & (anchors >= 0).all(axis=1) & (anchors < SIZE).all(axis=1))
    if not len(eligible):
        raise ValueError(f'{folder}: no visible in-frame queries at frame {start}')
    ids = rng.choice(eligible, min(target_pool, len(eligible)), replace=False)
    rgb = []
    for path in images[start:start + length]:
        with Image.open(path) as image:
            rgb.append(np.asarray(image.convert('RGB').resize(SIZE, Image.Resampling.BILINEAR)))
    gt = transform_uv(tracks[ids, start:start + length], transform).astype(np.float32)
    xy = np.concatenate((gt[:, 0], supports()))
    queries = np.column_stack((np.zeros(len(xy), dtype=np.float32), xy))
    return np.stack(rgb), queries, ids, gt, visible[ids, start:start + length], start


def candidate_targets(baseline, target_count, config):
    # A target with no trigger cannot reach confirmation regardless of the endpoint.
    scores = baseline.score[1:, :target_count]
    low = (~baseline.visible[1:, :target_count] | ~np.isfinite(scores)
           | (scores < config.trigger_threshold)
           | ~np.isfinite(baseline.tracks[1:, :target_count]).all(axis=2))
    if len(low) < config.trigger_frames:
        return np.array([], dtype=int)
    runs = np.lib.stride_tricks.sliding_window_view(low, config.trigger_frames, axis=0)
    return np.flatnonzero(runs.all(axis=2).any(axis=0))


def prepare_batch(batch, temporary, backend, args, config):
    for folder in batch:
        rgb, queries, ids, gt, visible, start = load_kubric(folder, SEED, args.frames)
        tracks, mask, scores, _ = backend.track(rgb, queries)
        baseline = Predictions(tracks, mask, scores)
        targets = candidate_targets(baseline, len(ids), config)[:args.targets]
        if args.collect_only and not len(targets):
            targets = [0]  # Exercise endpoint extraction in a collection smoke run.
        work = temporary / folder.name
        work.mkdir()
        np.save(work / 'rgb.npy', rgb)
        pairs = []
        for index in targets:
            clip = work / str(ids[index])
            clip.mkdir()
            (clip / 'rgb.npy').symlink_to(work / 'rgb.npy')
            subset = [index, *range(len(ids), len(queries))]
            point_ids = [str(ids[index]), *(f'support:{j}' for j in range(len(queries) - len(ids)))]
            write_json(clip / 'queries.json', [dict(point_id=pid, frame_id=0, x=float(x), y=float(y))
                                         for pid, (_, x, y) in zip(point_ids, queries[subset])])
            pairs.append((index, subset, point_ids, clip, clip / 'endpoint'))
        yield PreparedClip(folder.name, rgb, queries, baseline, pairs, gt, visible, start, ids)


def collect_clip(prepared, config, temporal):
    examples, labels, original, frames, point_ids = [], [], [], [], []
    baseline = prepared.baseline
    for index, subset, pids, clip, cache_path in prepared.targets:
        cache = EndpointCache(cache_path, clip, clip / 'queries.json')
        prediction = Predictions(baseline.tracks[:, subset], baseline.visible[:, subset],
                                 baseline.score[:, subset])

        def observe(reference, point, anchor, pending):
            # Timing learns from every prefix. Spatial training needs a complete episode.
            if not temporal and len(pending) < MAX_FRAMES:
                return
            frame, endpoint = pending[0]
            truth = prepared.ground_truth[index, frame]
            visible = prepared.visible[index, frame]
            if visible and not np.isfinite(truth).all():
                return
            if temporal and len(pending) > 1:
                examples[-1].append(temporal_features(pending, SIZE, anchor))
                return
            args = reference, point, anchor, frame, endpoint.xy, SIZE, config
            examples.append([temporal_features(pending, SIZE, anchor)] if temporal
                            else neighborhood_features(*args))
            original.append(reference_accepts(*args))
            labels.append(visible and (truth >= 0).all() and (truth < SIZE).all()
                          and np.linalg.norm(np.asarray(endpoint.xy) - truth) <= 4)
            frames.append(prepared.start + frame)
            point_ids.append(prepared.ids[index])

        recover(prepared.rgb, prepared.queries[subset], prediction, cache, None, config, pids, [0],
                observe_prefix=observe)

    width = MAX_FRAMES if temporal else config.neighbor_count
    features = temporal_model.FEATURES if temporal else neighborhood_model.FEATURES
    rows = np.zeros((len(examples), width, len(features)), dtype=np.float64 if temporal else np.float32)
    lengths = np.array([len(example) for example in examples], dtype=int)
    for i, example in enumerate(examples):
        rows[i, :len(example)] = example
    valid = dict(lengths=lengths) if temporal else dict(mask=np.arange(width) < lengths[:, None])
    return dict(rows=rows, **valid, labels=np.asarray(labels, dtype=bool if temporal else np.float32),
                original=np.asarray(original, dtype=bool), frames=np.asarray(frames, dtype=int),
                point_ids=np.asarray(point_ids, dtype=int))


def dataset_split(folders):
    if len(folders) < 3:
        return {'train': [path.name for path in folders], 'validation': [], 'test': []}
    ids = np.random.default_rng(SEED).permutation([path.name for path in folders]).tolist()
    holdout = max(1, round(len(ids) * 0.1))
    return {'train': ids[2 * holdout:], 'validation': ids[:holdout], 'test': ids[holdout:2 * holdout]}


def collect(folders, args, snapshot, config, output):
    pending = [folder for folder in folders if not (output / f'{folder.name}.npz').is_file()]
    if not pending:
        print('All candidate shards already collected', flush=True)
        return
    import torch
    from tracking_benchmark.adapters.alltracker_backend import AllTrackerBackend

    torch.manual_seed(SEED)
    backend = AllTrackerBackend(ALLTRACKER)
    scratch = os.environ.get('SLURM_TMPDIR') or os.environ.get('TMPDIR')
    for i in range(0, len(pending), args.batch_clips):
        batch = pending[i:i + args.batch_clips]
        with TemporaryDirectory(prefix='kubric-neighbors-', dir=scratch) as directory:
            backend.model.cuda()
            entries = list(prepare_batch(batch, Path(directory), backend, args, config))
            backend.model.cpu()
            torch.cuda.empty_cache()
            command = [DIT, '-u', EXTRACTOR, '--model-path', snapshot]
            endpoint_count = 0
            for entry in entries:
                for _, _, _, clip, cache_path in entry.targets:
                    command.extend(['--clip', clip, '--output', cache_path])
                    endpoint_count += 1
            if endpoint_count:
                print('Extracting', endpoint_count, 'endpoints for', ', '.join(f.name for f in batch), flush=True)
                subprocess.run(command, cwd=ROOT, check=True)
            for entry in entries:
                name = entry.name
                data = collect_clip(entry, config, args.heuristic == 'temporal')
                shard = output / f'{name}.npz'
                temporary = shard.with_suffix('.partial')
                with temporary.open('wb') as file:
                    np.savez_compressed(file, **data)
                temporary.replace(shard)
                print(f'Clip {name}: {len(data["labels"])} candidates, {int(data["labels"].sum())} positives',
                      flush=True)


def run(args, folders):
    weights = [ALLTRACKER, DI_CHECKPOINTS / 'model.pth', DI_CHECKPOINTS / 'pytorch_lora_weights.safetensors']
    snapshot = args.model_path.resolve()
    for path in (*weights, DIT, EXTRACTOR, snapshot / 'model_index.json'):
        if not path.is_file():
            raise FileNotFoundError(path)
    config = RecoveryConfig()
    split = dataset_split(folders)
    if not args.collect_only and not split['test']:
        raise ValueError('Training needs at least three clips. Use --collect-only for a smoke test.')
    sources = [*HERE.glob('*.py'), EXTRACTOR, ROOT / 'tracking_benchmark/adapters/alltracker_backend.py',
               *(ROOT / 'tracking_benchmark/recovery').glob('*.py')]
    plan = dict(heuristic=args.heuristic, dataset=str(args.dataset.resolve()), split=split, seed=SEED,
                frames=args.frames, targets=args.targets, proposal_pool=POOL_SIZE, label_error256=4,
                config=asdict(config), model_path=str(snapshot),
                hashes={str(p.relative_to(ROOT)): sha(p) for p in (*weights, *sources)})
    args.session.mkdir(parents=True, exist_ok=True)
    with (args.session / '.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        plan_path = args.session / 'plan.json'
        if plan_path.exists() and json.loads(plan_path.read_text()) != plan:
            raise ValueError('Dataset, settings or code changed. Use a new session label.')
        write_json(plan_path, plan)
        output = args.session / 'candidates'
        output.mkdir(exist_ok=True)
        collect(folders, args, snapshot, config, output)
        if not args.collect_only:
            datasets = {name: [output / f'{clip}.npz' for clip in ids] for name, ids in split.items()}
            if args.heuristic == 'temporal':
                from temporal import fit_temporal

                model, summary = fit_temporal(datasets)
            else:
                import torch
                from fit import fit

                torch.set_num_threads(2)
                model, summary = fit(datasets, SEED, config.neighbor_count)
            write_json(args.session / f'{args.heuristic}_model.json', model)
            write_json(args.session / 'training_report.json', summary)
            print(json.dumps(summary, indent=2), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, required=True)
    parser.add_argument('--heuristic', choices=('neighborhood', 'temporal'), default='neighborhood')
    parser.add_argument('--session', type=Path)
    parser.add_argument('--model-path', type=Path)
    parser.add_argument('--clip-limit', type=int)
    parser.add_argument('--frames', type=int, default=48)
    parser.add_argument('--targets', type=int, default=4)
    parser.add_argument('--batch-clips', type=int, default=8)
    parser.add_argument('--collect-only', action='store_true')
    parser.add_argument('--check-data', action='store_true', help='Decode the first selected clip without GPU')
    args = parser.parse_args()
    if args.frames < 8 or not 1 <= args.targets <= POOL_SIZE or args.batch_clips < 1:
        parser.error(f'Use at least 8 frames, 1–{POOL_SIZE} targets and a positive batch size')
    if args.clip_limit is not None and args.clip_limit < 1:
        parser.error('--clip-limit must be positive')
    folders = sorted(p for p in args.dataset.iterdir() if p.is_dir() and p.name.isascii() and p.name.isdecimal())
    if not folders:
        parser.error(f'No numbered Kubric folders under {args.dataset}')
    folders = folders[:args.clip_limit]
    print(f'Using {len(folders)} Kubric clips ({folders[0].name} through {folders[-1].name})', flush=True)
    if args.check_data:
        rgb, _, ids, gt, visible, start = load_kubric(folders[0], SEED, args.frames)
        print(f'{folders[0].name}: start={start}, RGB={rgb.shape}, points={len(ids)}, '
              f'trajectories={gt.shape}, visibility={visible.shape}')
        return
    if args.session is None or args.model_path is None:
        parser.error('--session and --model-path are required for collection and training')
    run(args, folders)


if __name__ == '__main__':
    main()
