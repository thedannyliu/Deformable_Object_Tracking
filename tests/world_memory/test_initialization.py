"""Action-role transfer preserves the pretrained projection on declared inputs."""
from pathlib import Path
import sys

import pytest
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.initialization import ACTION_WEIGHT, XYZ_COLUMNS, transfer_state, initialize_dynamics


def test_projection_equivalence_and_preservation_of_other_weights():
    generator = torch.Generator().manual_seed(18)
    source = {ACTION_WEIGHT: torch.randn(64, 8, generator=generator),
              'dynamics.block.weight': torch.randn(10, 10, generator=generator),
              'encoder.weight': torch.ones(3)}
    target = {ACTION_WEIGHT: torch.zeros(64, 7),
              'dynamics.block.weight': torch.zeros(10, 10), 'encoder.weight': torch.zeros(3)}
    result = transfer_state(source, target)
    inputs = torch.randn(20, 7, generator=generator)
    old = torch.zeros(20, 8)
    old[:, XYZ_COLUMNS] = inputs[:, :6]
    torch.testing.assert_close(inputs @ result[ACTION_WEIGHT].T, old @ source[ACTION_WEIGHT].T,
                               rtol=1e-5, atol=1e-5)
    torch.testing.assert_close(result['dynamics.block.weight'], source['dynamics.block.weight'], rtol=0, atol=0)
    assert not result[ACTION_WEIGHT][:, 6].any()
    assert 'encoder.weight' not in result
    assert not target[ACTION_WEIGHT].any()  # no mutation of inputs


@pytest.mark.parametrize('error', ['missing_key', 'unexpected_shape', 'nonfinite'])
def test_undeclared_transfer_is_rejected(error):
    source = {ACTION_WEIGHT: torch.ones(64, 8), 'dynamics.block': torch.ones(3)}
    target = {ACTION_WEIGHT: torch.ones(64, 7), 'dynamics.block': torch.zeros(3)}
    if error == 'missing_key': source.pop('dynamics.block')
    if error == 'unexpected_shape': source['dynamics.block'] = torch.ones(4)
    if error == 'nonfinite': source['dynamics.block'][0] = float('nan')
    with pytest.raises(ValueError): transfer_state(source, target)


def test_partial_initialization_cannot_reload_normalizer_or_codec(tmp_path):
    class DestructiveNormalizer(torch.nn.Module):
        def __init__(self):
            super().__init__()
            self.register_buffer('scale', torch.tensor([2., 3.]))

        def _load_from_state_dict(self, *args, **kwargs):
            raise AssertionError('Whole-model partial load would rebuild upstream normalizer')

    model = torch.nn.Module()
    model.dynamics = torch.nn.Module()
    model.dynamics.module = torch.nn.Module()
    model.dynamics.module.action_emd = torch.nn.Sequential(torch.nn.Linear(7, 64))
    model.normalizer = DestructiveNormalizer()
    model.encoder = torch.nn.Linear(3, 3)
    model.decoder = torch.nn.Linear(3, 3)
    before = {k: v.clone() for k, v in model.state_dict().items() if not k.startswith('dynamics.')}
    source = {k: v.clone() for k, v in model.state_dict().items()}
    source[ACTION_WEIGHT] = torch.ones(64, 8)
    source['encoder.weight'].fill_(999)
    source['decoder.weight'].fill_(999)
    path = tmp_path/'released.ckpt'
    torch.save(dict(state_dict=source), path)
    report = initialize_dynamics(model, path)
    assert report['normalizer_unchanged_verified']
    for key, value in before.items():
        torch.testing.assert_close(model.state_dict()[key], value, rtol=0, atol=0)
