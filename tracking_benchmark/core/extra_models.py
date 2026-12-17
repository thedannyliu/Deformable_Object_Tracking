"""Locally trained models evaluated on the frozen VR-Folding cohort, beside the six published systems.

Each entry of configs/ditalltracker_models.json (or the file named by $DITALLTRACKER_MODELS)
is one model id: the worker queue name, the adapter --model value and the report label.
See configs/ditalltracker_models.example.json for the fields.
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / 'configs/ditalltracker_models.json'
REQUIRED = ['checkpoint']  # cogvideox is also needed for DiTAllTracker checkpoints
DEFAULTS = dict(cogvideox=None, lora=None, width=512, iters=4, visibility_threshold=0.6, python=None,
                temporal_access='window lookahead', label=None)


def config_path():
    return Path(os.environ.get('DITALLTRACKER_MODELS', DEFAULT))


def load_extra_models():
    """Model id -> settings; empty if no config exists yet. Relative paths resolve against the repo root."""
    path = config_path()
    if not path.exists():
        return {}
    models = {}
    for name, spec in json.loads(path.read_text()).items():
        if name.startswith('_'):
            continue  # comment keys
        missing = [k for k in REQUIRED if not spec.get(k)]
        assert not missing, f'{path}: model {name} lacks {missing}'
        spec = {**DEFAULTS, **spec}
        for key in ['checkpoint', 'cogvideox', 'lora']:
            if spec[key]:
                spec[key] = str((ROOT / spec[key]).resolve()) if not Path(spec[key]).is_absolute() else spec[key]
        spec['label'] = spec['label'] or name
        models[name] = spec
    return models
