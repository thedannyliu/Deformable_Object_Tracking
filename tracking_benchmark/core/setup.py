"""Fetch the pinned starter tracker and verify its exact released weight bytes."""
import hashlib
import json
from pathlib import Path
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parents[2]


def setup_model():
    spec = json.loads((ROOT / 'configs/trackers.json').read_text())['co-tracker']
    repo = ROOT / 'external/co-tracker'
    repo.parent.mkdir(parents=True, exist_ok=True)
    if not repo.exists():
        subprocess.run(['git', 'clone', spec['url'], str(repo)], check=True)
        subprocess.run(['git', '-C', str(repo), 'checkout', spec['commit']], check=True)
    commit = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
    if commit != spec['commit']:
        raise ValueError('Existing CoTracker source differs from pinned commit; preserve it and use a fresh checkout')
    weight = spec['checkpoint']
    dest = ROOT / 'checkpoints' / weight['filename']
    dest.parent.mkdir(parents=True, exist_ok=True)
    candidate = dest if dest.exists() else dest.with_suffix('.partial')
    if not dest.exists():
        with urllib.request.urlopen(weight['url'], timeout=120) as response, candidate.open('wb') as output:
            while block := response.read(4 * 1024 * 1024):
                output.write(block)
    digest = hashlib.sha256()
    with candidate.open('rb') as source:
        while block := source.read(4 * 1024 * 1024):
            digest.update(block)
    if digest.hexdigest() != weight['sha256']:
        raise ValueError(f'Checkpoint SHA256 differs from benchmark release: {candidate}')
    if candidate != dest:
        candidate.replace(dest)
    print(f'Ready: CoTracker source {commit}, checkpoint SHA256 {digest.hexdigest()}')
