"""Provenance and immutable-run helpers, with no model imports."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import subprocess
import shutil
import time

ROOT = Path(os.environ.get('WORLD_MEMORY_ROOT', Path(__file__).resolve().parents[2])).resolve()


def sha256(path: str | Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def write_json(path: str | Path, value: object) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
    temporary.replace(path)


def read_json(path: str | Path):
    return json.loads(Path(path).read_text())


def code_version() -> dict:
    snapshot=Path(__file__).resolve().parents[2]/'snapshot.json'
    if snapshot.exists() and snapshot.parent!=ROOT:
        commit=read_json(snapshot)['commit']
    else:
        commit = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    files = sorted(Path(__file__).parent.glob('*.py'))
    return {'commit': commit, 'package_sha256': {p.name: sha256(p) for p in files}}


def runtime() -> dict:
    return {'host': os.uname().nodename, 'slurm_job_id': os.environ.get('SLURM_JOB_ID'),
            'slurm_step_id': os.environ.get('SLURM_STEP_ID'), 'unix_time': time.time()}


def specification_hash(spec: dict) -> str:
    return hashlib.sha256(json.dumps(spec, sort_keys=True, allow_nan=False).encode()).hexdigest()


def snapshot_package(destination: Path):
    destination.mkdir(parents=True,exist_ok=False)
    target=destination/'scripts/world_memory'
    shutil.copytree(Path(__file__).parent,target,ignore=shutil.ignore_patterns('__pycache__'))
    write_json(destination/'snapshot.json',code_version())
    return destination
