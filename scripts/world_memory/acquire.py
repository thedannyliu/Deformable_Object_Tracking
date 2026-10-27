"""Acquire an explicit allowlist of pinned public IWS artifacts."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shutil
import time
import urllib.request

from .core import ROOT, read_json, sha256, write_json

MODEL_REVISION = '6705a00b8366d2399e41154c60bf6bb5c1e42a60'
DATA_REVISION = '987c175bcc29ddd0f6e6e3096b2c20df300253b0'
TASKS = {'pusht': 'pusht_cam1', 'bimanual_rope': 'bimanual_rope_cam0'}
KINEMATICS_REVISION = '805ea8bbb58eb2bf727d05970b7e287c99b82b42'


def download(item: dict) -> dict:
    path = ROOT / item['destination']
    record = path.with_name(path.name + '.acquisition.json')
    if record.exists() and path.exists():
        old = read_json(record)
        if old['url'] == item['url'] and sha256(path) == old['sha256']:
            return dict(old, reused=True)
        raise ValueError(f'Existing artifact differs: {path}')
    if path.exists():
        raise ValueError(f'Unregistered existing artifact: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    started = time.time()
    partial = path.with_name(path.name + '.partial')
    for attempt in range(3):
        try:
            request = urllib.request.Request(item['url'], headers={'User-Agent': 'world-memory-research/1'})
            with urllib.request.urlopen(request, timeout=120) as response, partial.open('wb') as target:
                shutil.copyfileobj(response, target, 8 * 1024 * 1024)
            if partial.stat().st_size == 0:
                raise ValueError('Empty download')
            partial.replace(path)
            result = dict(item, sha256=sha256(path), bytes=path.stat().st_size,
                          elapsed_seconds=time.time()-started, attempts=attempt+1)
            write_json(record, result)
            print(f"ACQUIRED {item['destination']} {result['bytes']} bytes", flush=True)
            return result
        except Exception as error:
            # Exception text can contain signed redirect URLs; retain its type only.
            write_json(path.with_name(path.name + f'.failure{attempt}.json'),
                       dict(item, error_type=type(error).__name__, attempt=attempt+1))
            if attempt == 2:
                raise RuntimeError(f'Acquisition failed: {item["destination"]}, {type(error).__name__}') from None
            time.sleep(2)


def acquire(episodes: int, workers: int = 2):
    if not 1 <= episodes <= 5:
        raise ValueError('Pinned mini val subset has at most five episodes per task')
    items = [dict(url=f'https://raw.githubusercontent.com/WangYixuan12/yixuan_utilities/{KINEMATICS_REVISION}/src/yixuan_utilities/assets/robot/trossen_description/vx300s.urdf',
                  destination='data/world_memory/assets/vx300s.urdf',revision=KINEMATICS_REVISION)]
    for task, model in TASKS.items():
        for suffix in ['checkpoints/best.ckpt', '.hydra/config.yaml']:
            items.append(dict(url=f'https://huggingface.co/yixuan1999/interactive-world-sim-checkpoints/resolve/{MODEL_REVISION}/{model}/{suffix}',
                              destination=f'checkpoints/iws/{model}/{suffix}', revision=MODEL_REVISION))
        for episode in range(episodes):
            items.append(dict(url=f'https://huggingface.co/datasets/yixuan1999/interactive-world-sim-min-data/resolve/{DATA_REVISION}/{task}/val/episode_{episode}.hdf5',
                              destination=f'data/world_memory/iws_real/{task}/val/episode_{episode}.hdf5', revision=DATA_REVISION))
    manifest = ROOT/'results/world_memory/bootstrap/acquisition.json'
    write_json(manifest, {'status': 'running', 'planned': items})
    with ThreadPoolExecutor(max_workers=workers) as pool:
        records = list(pool.map(download, items))
    write_json(manifest, {'status': 'completed', 'artifacts': records})
    return records
