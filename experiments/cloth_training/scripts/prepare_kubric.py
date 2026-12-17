#!/usr/bin/env python3
"""Download, checksum, safely extract and validate the pinned CoTracker3 subset."""
import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
import hashlib
import importlib
import json
import os
from pathlib import Path, PurePosixPath
import pickle
import re
import shutil
import struct
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.request
import uuid

import numpy as np
from PIL import Image

WORK = Path('/storage/ice1/2/9/eliu354/Projects/Deformable-Tracking')
SHARED = Path('/storage/ice-shared/cs8803dml/Deformable-Tracking')
DATA = SHARED/'data/CoTracker3_Kubric/train'
META = SHARED/'metadata'
LOCK = threading.Lock()
STOP = threading.Event()
STATE = {'dataset': 'facebook/CoTracker3_Kubric', 'state': 'starting', 'completed': 0,
         'requested': 0, 'sequences': {}, 'errors': {}}


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name+'.tmp-'+uuid.uuid4().hex)
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def update(seq=None, **values):
    with LOCK:
        if seq is None:
            STATE.update(values)
        else:
            STATE['sequences'].setdefault(seq, {}).update(values)
        STATE['updated_unix'] = time.time()
        atomic_json(META/'preparation_status.json', STATE)
        print(time.strftime('%Y-%m-%d %H:%M:%S UTC', time.gmtime()), seq or 'ALL',
              json.dumps(values), flush=True)


class NumpyOnlyUnpickler(pickle.Unpickler):
    ALLOWED = {
        ('numpy', 'ndarray'), ('numpy', 'dtype'),
        ('numpy.core.multiarray', '_reconstruct'), ('numpy._core.multiarray', '_reconstruct'),
        ('numpy.core.multiarray', 'scalar'), ('numpy._core.multiarray', 'scalar'),
        ('numpy.core.numeric', '_frombuffer'), ('numpy._core.numeric', '_frombuffer'),
        ('builtins', 'set'), ('builtins', 'slice'), ('_codecs', 'encode'),
    }

    def find_class(self, module, name):
        if (module, name) not in self.ALLOWED:
            raise pickle.UnpicklingError('Non-numpy pickle global rejected: '+module+'.'+name)
        return getattr(importlib.import_module(module), name)


def load_annotations(path):
    with path.open('rb') as f:
        version = np.lib.format.read_magic(f)
        if version == (1, 0):
            shape, order, dtype = np.lib.format.read_array_header_1_0(f)
        elif version == (2, 0):
            shape, order, dtype = np.lib.format.read_array_header_2_0(f)
        else:
            raise ValueError('Unsupported annotation npy header '+str(version))
        assert dtype.hasobject and shape == (), (dtype, shape)
        array = NumpyOnlyUnpickler(f).load()
    assert isinstance(array, np.ndarray) and array.shape == ()
    result = array.item()
    assert isinstance(result, dict)
    return result


def sha256(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def download(entry, revision, target, seq):
    url = ('https://huggingface.co/datasets/facebook/CoTracker3_Kubric/resolve/' +
           revision+'/'+entry['path'])
    expected = entry['lfs']['oid']
    for attempt in range(8):
        try:
            start = target.stat().st_size if target.exists() else 0
            if start > entry['size']:
                target.unlink()
                start = 0
            headers = {'User-Agent': 'Deformable-Tracking dataset preparation/1.0'}
            if start:
                headers['Range'] = 'bytes='+str(start)+'-'
            # Refresh the resolver URL so cached, expired Xet redirects are not reused.
            request = urllib.request.Request(url+'?download=true&nonce='+str(time.time_ns()), headers=headers)
            with urllib.request.urlopen(request, timeout=90) as response:
                if start and response.status != 206:
                    start = 0
                mode = 'ab' if start else 'wb'
                with target.open(mode) as out:
                    last = 0.0
                    while True:
                        block = response.read(1024*1024)
                        if not block:
                            break
                        out.write(block)
                        if time.monotonic()-last > 15:
                            update(seq, phase='downloading', downloaded_bytes=out.tell(), archive_bytes=entry['size'])
                            last = time.monotonic()
            assert target.stat().st_size == entry['size'], 'Incomplete archive byte count'
            assert sha256(target) == expected, 'Archive SHA256 mismatch'
            update(seq, phase='archive_verified', downloaded_bytes=entry['size'], archive_bytes=entry['size'])
            return url
        except Exception as exc:
            if target.exists() and (target.stat().st_size >= entry['size']):
                target.unlink()
            code = getattr(exc, 'code', None)
            update(seq, phase='retrying', attempt=attempt+1,
                   error=type(exc).__name__ + (' HTTP '+str(code) if code else ''))
            if attempt == 7:
                raise
            time.sleep(min(60, 2**attempt))


def validate(root, seq):
    annotation = root/(seq+'.npy')
    frames = sorted((root/'frames').iterdir())
    assert len(frames) == 120 and all(p.is_file() for p in frames), len(frames)
    ids = [int(re.findall(r'\d+', p.stem)[-1]) for p in frames]
    assert len(set(ids)) == 120 and all(b-a == 1 for a,b in zip(ids,ids[1:])), ids[:12]
    for frame in frames:
        with Image.open(frame) as image:
            image.load()
            assert image.size == (512, 512) and image.mode == 'RGB', (frame.name, image.size, image.mode)
    annotations = load_annotations(annotation)
    coords = annotations['coords']
    visibility = annotations['visibility']
    assert isinstance(coords, np.ndarray) and coords.ndim == 3 and coords.shape[1:] == (120, 2), coords.shape
    assert isinstance(visibility, np.ndarray) and visibility.shape == coords.shape[:2], visibility.shape
    assert np.issubdtype(coords.dtype, np.number)
    assert np.isin(visibility, (0, 1)).all()
    finite_pairs = np.isfinite(coords).all(axis=-1)
    nonfinite_pairs = ~finite_pairs
    # Native occluded coordinates may be infinite. The official parser filters
    # nonfinite trajectories via its all-frames norm check before sampling.
    assert not (nonfinite_pairs & ~visibility.astype(bool)).any(), 'Nonfinite visible coordinates'
    assert int(finite_pairs.all(axis=1).sum()) >= 768, 'Too few entirely finite trajectories'
    assert coords.shape[0] >= 768, coords.shape
    files = []
    for path in sorted(root.rglob('*')):
        assert not path.is_symlink(), path
        if path.is_file():
            files.append({'path': str(path.relative_to(root)), 'bytes': path.stat().st_size,
                          'sha256': sha256(path)})
    return {'frames': 120, 'height': 512, 'width': 512, 'channels': 3,
            'frame_file_indices': ids,
            'trajectory_shape_N_T_XY': list(coords.shape), 'trajectory_dtype': str(coords.dtype),
            'visibility_shape_N_T': list(visibility.shape), 'visibility_dtype': str(visibility.dtype),
            'stored_visibility_semantics': 'True/1 is occluded; official parser applies logical_not then transposes',
            'nonfinite_coordinate_values': int((~np.isfinite(coords)).sum()),
            'nonfinite_point_frame_pairs': int(nonfinite_pairs.sum()),
            'tracks_with_nonfinite_values': int(nonfinite_pairs.any(axis=1).sum()),
            'all_nonfinite_pairs_occluded': bool(not (nonfinite_pairs & ~visibility.astype(bool)).any()),
            'fully_finite_trajectories': int(finite_pairs.all(axis=1).sum()),
            'annotation_keys': sorted(map(str, annotations)),
            'unoccluded_points_first_frame': int(np.logical_not(visibility[:,0]).sum()),
            'unoccluded_points_middle_frame': int(np.logical_not(visibility[:,60]).sum()),
            'extracted_bytes': sum(x['bytes'] for x in files), 'files': files}


def prepare(entry, revision):
    if STOP.is_set():
        raise RuntimeError('Preparation stopped after another sequence failed')
    seq = entry['path'].removesuffix('.tar.gz')
    record_path = META/'sequences'/(seq+'.json')
    if record_path.exists() and (DATA/seq).is_dir():
        record = json.loads(record_path.read_text())
        assert record['revision'] == revision and record['archive_sha256'] == entry['lfs']['oid']
        update(seq, phase='ready_cached')
        return record
    update(seq, phase='starting')
    tmpbase = Path(os.environ.get('TMPDIR', '/tmp'))
    tmpbase.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='cotracker-kubric-'+seq+'-', dir=tmpbase) as local:
        archive = Path(local)/(seq+'.tar.gz')
        url = download(entry, revision, archive, seq)
        stage = SHARED/'.staging'/(seq+'-'+uuid.uuid4().hex)
        stage.mkdir()
        try:
            with tarfile.open(archive, 'r:gz') as tar:
                members = tar.getmembers()
                for member in members:
                    parts = PurePosixPath(member.name).parts
                    assert not member.name.startswith('/') and '..' not in parts, member.name
                    assert member.isfile() or member.isdir(), 'Archive special entry rejected: '+member.name
                expanded = sum(x.size for x in members if x.isfile())
                if seq == '0000':
                    atomic_json(META/'pilot_archive_layout.json',
                                {'expanded_bytes': expanded, 'members': [
                                    {'path': x.name, 'bytes': x.size, 'file': x.isfile()}
                                    for x in members]})
                assert shutil.disk_usage(SHARED).free > expanded+20*2**30, 'Insufficient shared free space reserve'
                update(seq, phase='extracting', expanded_bytes=expanded)
                tar.extractall(stage, members=members, filter='data')
            candidates = list(stage.rglob(seq+'.npy'))
            assert len(candidates) == 1, [str(x) for x in candidates]
            root = candidates[0].parent
            assert root.name == seq and (root/'frames').is_dir(), str(root)
            assert all((root == x or root in x.parents) for x in stage.rglob('*') if x.is_file())
            update(seq, phase='validating')
            record = validate(root, seq)
            record.update(sequence_id=seq, source_archive=entry['path'], source_url=url,
                          revision=revision, archive_sha256=entry['lfs']['oid'],
                          archive_bytes=entry['size'], tar_expanded_bytes=expanded,
                          relative_path='data/CoTracker3_Kubric/train/'+seq, status='ready')
            destination = DATA/seq
            if destination.exists():
                existing = validate(destination, seq)
                assert existing['files'] == record['files'], 'Different preexisting sequence; refusing overwrite'
            else:
                root.rename(destination)
            atomic_json(record_path, record)
            update(seq, phase='ready', points=record['trajectory_shape_N_T_XY'][0],
                   expanded_bytes=record['extracted_bytes'])
            return record
        finally:
            assert stage.parent == SHARED/'.staging' and stage.resolve() == stage
            shutil.rmtree(stage)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--limit', type=int, default=1)
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    assert 1 <= args.limit <= 500 and 1 <= args.workers <= 4
    assert SHARED.resolve() == SHARED and DATA.is_dir()
    selection = json.loads((WORK/'metadata/source_selection.json').read_text())
    if args.limit > 1:
        pilot = json.loads((META/'summary_1.json').read_text())
        already = sum(1 for x in selection['archives'][:args.limit]
                      if (META/'sequences'/(x['path'].removesuffix('.tar.gz')+'.json')).is_file())
        forecast = pilot['extracted_bytes'] * max(0, args.limit-already)
        assert shutil.disk_usage(SHARED).free > forecast*1.15+20*2**30, 'Shared space forecast exceeds reserve'
    STATE.update(requested=args.limit, revision=selection['revision'])
    update(state='preparing')
    records = []
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures = {pool.submit(prepare, e, selection['revision']): e['path'] for e in selection['archives'][:args.limit]}
        for future in as_completed(futures):
            name = futures[future]
            try:
                records.append(future.result())
                update(completed=len(records))
            except Exception as exc:
                STOP.set()
                for pending in futures:
                    pending.cancel()
                with LOCK:
                    STATE['errors'][name] = type(exc).__name__+': '+str(exc)
                update(state='error')
                raise
    records.sort(key=lambda x: x['sequence_id'])
    summary = {'status': 'ready', 'count': len(records), 'revision': selection['revision'],
               'selection': selection['selection'], 'frames': sum(x['frames'] for x in records),
               'extracted_bytes': sum(x['extracted_bytes'] for x in records),
               'archive_bytes_downloaded': sum(x['archive_bytes'] for x in records),
               'dataset_root': str(DATA), 'sequence_ids': [x['sequence_id'] for x in records],
               'archives_retained': False, 'validation': 'archive SHA256, safe extraction, all images decoded, numpy shapes/finite visible coordinates and occluded nonfinite tracking, per-file SHA256'}
    atomic_json(META/('summary_'+str(args.limit)+'.json'), summary)
    (SHARED/'manifests'/('sequences_'+str(args.limit)+'.txt')).write_text(''.join(x['sequence_id']+'\n' for x in records))
    with (SHARED/'manifests'/('sequences_'+str(args.limit)+'.jsonl')).open('w') as f:
        for record in records:
            f.write(json.dumps({k:v for k,v in record.items() if k!='files'})+'\n')
    update(state='complete', completed=len(records), summary=summary)


if __name__ == '__main__':
    main()

