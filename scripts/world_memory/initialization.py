"""Explicit normalized-role transfer of released dynamics to simulated actions."""
from pathlib import Path

import torch

from .core import sha256


ACTION_WEIGHT = 'dynamics.module.action_emd.0.weight'
# New actions: left XYZ, right XYZ, announced occluder. Released rope input:
# right XYZ/gripper, left XYZ/gripper (upstream action_utils.py convention).
# This is an initialization in normalized coordinates, not physical calibration.
XYZ_COLUMNS = [4, 5, 6, 0, 1, 2]


def transfer_state(source, target):
    """Preserve every dynamics tensor except the declared8->7 action projection."""
    keys = {k for k in target if k.startswith('dynamics.')}
    source_keys = {k for k in source if k.startswith('dynamics.')}
    if keys != source_keys:
        raise ValueError('Released/target dynamics tensor keys differ')
    values = {}
    for key in sorted(keys):
        actual, expected = source[key], target[key]
        if key == ACTION_WEIGHT:
            if actual.shape != (64, 8) or expected.shape != (64, 7):
                raise ValueError('Expected released8 and simulated7 action inputs')
            value = torch.zeros_like(expected)
            value[:, :6] = actual[:, XYZ_COLUMNS].to(value)
        else:
            if actual.shape != expected.shape:
                raise ValueError(f'Undeclared dynamics shape mismatch: {key}')
            value = actual.to(expected).clone()
        if not torch.isfinite(value).all():
            raise ValueError(f'Nonfinite initialization: {key}')
        values[key] = value
    if ACTION_WEIGHT not in values:
        raise ValueError('Missing declared action projection')
    return values


def initialize_dynamics(model, checkpoint):
    checkpoint = Path(checkpoint).resolve()
    source = torch.load(checkpoint, map_location='cpu', weights_only=False)['state_dict']
    values = transfer_state(source, model.state_dict())
    normalizer = {k: v.detach().clone() for k, v in model.normalizer.state_dict().items()}
    # Upstream DictOfTensorMixin reconstructs itself even on partial whole-model
    # loads. Loading only the dynamics child avoids clearing its sibling state.
    model.dynamics.load_state_dict({k.removeprefix('dynamics.'): v for k, v in values.items()}, strict=True)
    assert set(normalizer) == set(model.normalizer.state_dict())
    for key, value in normalizer.items():
        torch.testing.assert_close(model.normalizer.state_dict()[key], value, rtol=0, atol=0)
    for key, value in values.items():
        torch.testing.assert_close(model.state_dict()[key].cpu(), value.cpu(), rtol=0, atol=0)
    return dict(type='released_rope_dynamics_normalized_role_warmstart', path=str(checkpoint),
                sha256=sha256(checkpoint), tensors=len(values),
                unchanged_tensor_keys=[k for k in values if k != ACTION_WEIGHT],
                adapted_tensor=ACTION_WEIGHT, source_shape=[64, 8], target_shape=[64, 7],
                normalizer_unchanged_verified=True,
                new_xyz_source_columns=XYZ_COLUMNS, new_occluder_column='zero',
                released_gripper_inputs='fixed normalized0 for initialization equivalence only',
                normalization='Keep simulation train-only action normalizer. Copy columns in normalized-role coordinates, no claim raw world coordinates or robot semantics are calibrated.',
                codec='Keep shared adapted simulation AE, same as scratch comparator. Adapted encoder latent coordinates may differ from released encoder; transfer effectiveness must be measured.',
                scope='Initialization plus fine-tuning, not unchanged released model or zero-shot transfer.')
