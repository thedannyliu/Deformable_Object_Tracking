"""Locally trained models evaluated on the frozen VR-Folding cohort, beside the published systems.

Each entry of configs/ditalltracker_models.json (or the file named by $DITALLTRACKER_MODELS) names one
checkpoint. Every entry is evaluated under each of the fixed EVAL_SETTINGS below, as the model id
`<name>_<setting>` (e.g. `quick_dit_512`, `quick_dit_256`): that id is the worker queue name, the
adapter --model value and the report key. See configs/ditalltracker_models.example.json for the fields
and docs/experiments/2026-12-17-vr-fair100-ditalltracker/README.md for the protocol.
"""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT = ROOT / 'configs/ditalltracker_models.json'
REQUIRED = ['checkpoint']  # cogvideox is also needed for DiTAllTracker checkpoints
DEFAULTS = dict(cogvideox=None, lora=None, python=None, temporal_access='window lookahead', label=None)

# The benchmark clips are 256x256 RGB (metadata.json working_wh). Both settings keep DiTallTracker's
# training iteration count (4, train_kubric_frac.py) and the published visibility rule, so they differ
# only in input resolution. The resize itself is done in tracking_benchmark/adapters/run_ditalltracker.py.
EVAL_SETTINGS = {
    '512': dict(width=512, iters=4, visibility_threshold=0.6, short='512 px (bilinear 2x upsampling), 4 iters',
                resize='bilinear upsampling 256x256 -> 512x512 (cv2.INTER_LINEAR), as the published AllTracker row; '
                       'closest to the 384x512 DiTallTracker training crops'),
    '256': dict(width=256, iters=4, visibility_threshold=0.6, short='256 px (native), 4 iters',
                resize="none: native 256x256, the input size of Danny's WAN + AllTracker and native AllTracker runs"),
}
PER_SETTING = set(next(iter(EVAL_SETTINGS.values())))  # fields that only EVAL_SETTINGS may set


def config_path():
    return Path(os.environ.get('DITALLTRACKER_MODELS', DEFAULT))


def load_checkpoints():
    """Config entry name -> settings shared by all evaluation settings; empty if no config exists yet."""
    path = config_path()
    if not path.exists():
        return {}
    entries = {}
    for name, spec in json.loads(path.read_text()).items():
        if name.startswith('_'):
            continue  # comment keys
        missing = [k for k in REQUIRED if not spec.get(k)]
        assert not missing, f'{path}: model {name} lacks {missing}'
        fixed = sorted(PER_SETTING & set(spec))
        assert not fixed, (f'{path}: model {name} sets {fixed}; these now come from EVAL_SETTINGS in '
                           f'{Path(__file__).relative_to(ROOT)} (one run per setting), so remove them')
        assert not any(name.endswith(f'_{s}') for s in EVAL_SETTINGS), f'{path}: {name} must not end in a setting suffix'
        spec = {**DEFAULTS, **spec}
        for key in ['checkpoint', 'cogvideox', 'lora']:
            if spec[key]:
                spec[key] = str((ROOT / spec[key]).resolve()) if not Path(spec[key]).is_absolute() else spec[key]
        spec['label'] = spec['label'] or name
        entries[name] = spec
    return entries


def load_extra_models():
    """Model id `<name>_<setting>` -> full settings, one per config entry and evaluation setting."""
    models = {}
    for name, spec in load_checkpoints().items():
        for setting, values in EVAL_SETTINGS.items():
            models[f'{name}_{setting}'] = dict(spec, **values, base=name, setting=setting,
                                               label=f"{spec['label']}, {setting} px")
    return models
