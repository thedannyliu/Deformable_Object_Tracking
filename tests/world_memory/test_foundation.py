"""Tests target temporal leakage, privileged access and missing-object penalties."""
from pathlib import Path
import sys

import numpy as np
import torch
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.foundation import image_metrics, observed_sequence, teacher_forced, validation_sources, diagnostic_options


class RecordingAdapter:
    def __init__(self):
        self.frames = []

    def step(self, history, conditioning, seed, frame):
        self.frames.append((frame, history.clone(), conditioning.copy()))
        return history.sum(1, keepdim=True)


def test_teacher_forcing_never_reads_current_or_future_target():
    latents = torch.arange(96, dtype=torch.float32).reshape(96, 1, 1, 1)
    controls = np.repeat(np.arange(96)[:, None], 7, axis=1)
    first = RecordingAdapter()
    baseline = teacher_forced(first, latents, controls)
    changed = latents.clone()
    changed[50:] += 10000
    other = teacher_forced(RecordingAdapter(), changed, controls)
    np.testing.assert_array_equal(baseline[:19], other[:19])  # targets32..50
    assert not np.array_equal(baseline[19], other[19])  # target51 may read frame50
    for frame, history, actions in first.frames:
        np.testing.assert_array_equal(history[0, :, 0, 0, 0], np.arange(frame-9, frame))
        np.testing.assert_array_equal(actions[:, 0], np.arange(frame-9, frame+1))


def test_selection_cannot_use_test_or_favorable_motion():
    sources = [dict(kind='rope', split=split, regime=regime, seed=seed)
               for split, seed in [('test', 0), ('val', 10002), ('val', 10001)]
               for regime in ['static', 'moving', 'contact']]
    selected = validation_sources(dict(sources=sources[::-1]), 'rope')
    assert [s['regime'] for s in selected] == ['static', 'moving', 'contact']
    assert all(s['split'] == 'val' and s['seed'] == 10001 for s in selected)


def test_mask_copy_and_absent_prediction_is_not_success():
    clean = np.zeros((96, 128, 128, 3), np.uint8)
    observed = observed_sequence(clean, 18)
    assert not clean.any()
    assert np.array_equal(np.flatnonzero(observed.any((1, 2, 3))), np.arange(32, 50))
    target = clean[32:].copy()
    target[:, 50:60, 50:60] = [25, 90, 200]
    mask = np.zeros((64, 128, 128), bool)
    mask[:, 50:60, 50:60] = True
    result = image_metrics(np.zeros_like(target), target, mask, 'rope')
    assert result['object_iou'] == [0.0]*64
    assert all(x > 0 for x in result['object_mse'])
    assert result['tool_color_mse'] == [None]*64  # undefined denominator, not zero error


def test_explicit_checkpoint_diagnosis_keeps_default_protocol():
    assert diagnostic_options({}) == (['clean', 'occlusion'], [0, 18], {})
    assert diagnostic_options({'foundation_check': {'conditions': ['clean'], 'lengths': [0]}}) == (['clean'], [0], {})
    for options in [{'conditions': ['test']}, {'conditions': ['clean', 'clean']}, {'lengths': [1.5]}, {'lengths': [65]}]:
        with pytest.raises(ValueError): diagnostic_options({'foundation_check': options})
