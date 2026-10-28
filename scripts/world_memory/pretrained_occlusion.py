"""Released real PushT weights: paired clean / timed partial / timed full inputs.

No fitting and no environment synthesis. RGB is stored/scored as explicitly
quantized uint8; predicted latents remain float32. Branch patches are lossless.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import time

import numpy as np

from .core import ROOT, code_version, read_json, runtime, sha256, snapshot_package, write_json


def observed_rgb(rgb, source, condition):
    result = np.array(rgb, copy=True)
    if condition != 'clean':
        x0, y0, x1, y1 = source[condition]
        start, stop = source['window']
        if not (0 <= x0 < x1 <= rgb.shape[2] and 0 <= y0 < y1 <= rgb.shape[1]
                and 0 < start < stop < len(rgb)):
            raise ValueError('Invalid fixed ROI / time window')
        result[start:stop, y0:y1, x0:x1] = 0
    return result


def pack_patch(reference, branch, allowed):
    """Store every differing frame; reject differences outside causal support."""
    if reference.shape != branch.shape or reference.dtype != branch.dtype:
        raise ValueError('Patch dtype / shape mismatch')
    different = np.flatnonzero(np.any(reference != branch, axis=tuple(range(1, branch.ndim))))
    if not set(different).issubset(set(allowed)):
        raise ValueError(f'Unexpected causal differences: {different.tolist()}')
    return different, branch[different].copy()


def unpack_patch(reference, indices, values):
    if (len(indices) != len(values) or len(set(indices.tolist())) != len(indices)
            or np.any(indices < 0) or np.any(indices >= len(reference))
            or reference.dtype != values.dtype or reference.shape[1:] != values.shape[1:]):
        raise ValueError('Invalid lossless patch')
    result = reference.copy()
    result[indices] = values
    return result


def causal_support(source, history):
    start, stop = source['window']
    # Observation start arrives AFTER prediction(start). Last masked RGB is stop-1.
    return range(start+1, min(source['frames'], stop+history))


def quantize(rgb):
    if not np.isfinite(rgb).all():
        raise ValueError('Non-finite decoder output')
    return np.clip(np.asarray(rgb)*255, 0, 255).astype(np.uint8)


def plan(config_path, output):
    from .data import load_episode
    config = read_json(config_path)
    if config['history'] != 9 or config['conditions'] != ['clean', 'partial', 'full']:
        raise ValueError('Requires preregistered three-way H9 design')
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    model_dir = ROOT/'checkpoints/iws/pusht_cam1'
    manifest = dict(config=config, config_sha256=sha256(config_path), code=code_version(),
                    models={name: sha256(model_dir/name) for name in
                            ['checkpoints/best.ckpt', '.hydra/config.yaml']}, sources={})
    for source in config['sources']:
        ep = load_episode('pusht', source['episode'])
        if ep.metadata['camera'] != 'camera_1_color' or ep.conditioning.shape[1] != 4:
            raise ValueError('Released real PushT camera / actions differ')
        if not np.array_equal(ep.source_frames[:source['frames']], np.arange(source['frames'])):
            raise ValueError('Source frames changed')
        manifest['sources'][str(source['episode'])] = ep.metadata
        for condition in config['conditions']:
            observed_rgb(ep.rgb[:source['frames']], source, condition)
    write_json(output/'manifest.json', manifest)
    snapshot_package(output/'code')


def tensor_digest(model):
    """Includes every parameter and buffer, not just a few sampled weights."""
    result = {}
    for group in ['encoder', 'dynamics', 'decoder', 'normalizer']:
        digest = hashlib.sha256()
        for name, value in sorted(getattr(model, group).state_dict().items()):
            array = value.detach().cpu().contiguous().numpy()
            digest.update(name.encode()); digest.update(str(array.dtype).encode())
            digest.update(str(array.shape).encode()); digest.update(array.tobytes())
        result[group] = digest.hexdigest()
    return result


def run(manifest_path):
    import torch
    from .data import load_episode
    from .iws import IWSAdapter
    manifest_path = Path(manifest_path).resolve()
    root = manifest_path.parent; manifest = read_json(manifest_path); config = manifest['config']
    if code_version()['package_sha256'] != manifest['code']['package_sha256']:
        raise ValueError('Execute frozen package')
    adapter = IWSAdapter('pusht')
    assert adapter.context == config['history']
    assert adapter.metadata['checkpoint_sha256'] == manifest['models']['checkpoints/best.ckpt']
    assert adapter.metadata['config_sha256'] == manifest['models']['.hydra/config.yaml']
    original_state = tensor_digest(adapter.model)
    completed = []
    for source in config['sources']:
        ep = load_episode('pusht', source['episode']); n = source['frames']
        assert ep.metadata == manifest['sources'][str(source['episode'])]
        baseline = None
        for condition in config['conditions']:
            case = f"episode{source['episode']}_{condition}"
            target = root/'runs'/case; target.mkdir(parents=True, exist_ok=False)
            write_json(target/'status.json', dict(status='running', **runtime()))
            counts = dict(adapter.counts); started = time.perf_counter()
            observed = observed_rgb(ep.rgb[:n], source, condition)
            bank = adapter.encode(observed[0])[:, None]
            rgb0 = quantize(adapter.decode(bank[:, 0], config['seed'], 0))
            arrays = dict(predicted_rgb=[rgb0], latent=[bank[0, 0].cpu().numpy()],
                          current_ae_rgb=[rgb0])
            timeline = []
            for t in range(1, n):
                bank = bank[:, -config['history']:]; first = t-bank.shape[1]
                z = adapter.step(bank, ep.conditioning[first:t+1], config['seed'], t)
                arrays['predicted_rgb'].append(quantize(adapter.decode(z[:, 0], config['seed'], t)))
                arrays['latent'].append(z[0, 0].cpu().numpy())
                # No current/future RGB enters prediction(t). AE is privileged AFTER save.
                update = adapter.encode(observed[t])[:, None]
                arrays['current_ae_rgb'].append(quantize(adapter.decode(update[:, 0], config['seed'], t)))
                timeline.append(dict(prediction_frame=t, history_frames=list(range(first, t)),
                                     conditioning_frames=list(range(first, t+1)),
                                     observation_encoded_after_prediction=t))
                bank = torch.cat([bank, update], dim=1)[:, -config['history']:]
                if t % 40 == 0: print(case, t, flush=True)
            torch.cuda.synchronize()
            arrays = {key: np.asarray(value) for key, value in arrays.items()}
            assert arrays['latent'].dtype == np.float32
            assert np.isfinite(arrays['latent']).all()
            if baseline is None:
                baseline = arrays
                np.savez_compressed(target/'arrays.npz', **arrays, source_frame_ids=ep.source_frames[:n],
                                    timestamps=ep.timestamps[:n], conditioning=ep.conditioning[:n])
                storage = dict(format='full', baseline_case=None)
            else:
                patch = {}; changed = {}
                for key, value in arrays.items():
                    allowed = range(*source['window']) if key == 'current_ae_rgb' else causal_support(source, config['history'])
                    indices, values = pack_patch(baseline[key], value, allowed)
                    assert np.array_equal(unpack_patch(baseline[key], indices, values), value)
                    patch[key+'_indices'] = indices; patch[key+'_values'] = values
                    changed[key] = indices.tolist()
                np.savez_compressed(target/'arrays.npz', **patch)
                storage = dict(format='lossless_frame_patch', baseline_case=f"episode{source['episode']}_clean",
                               baseline_sha256=sha256(root/'runs'/f"episode{source['episode']}_clean"/'arrays.npz'),
                               changed_frames=changed)
            record = dict(case=case, condition=condition, source_design=source, source=ep.metadata,
                          model=adapter.metadata, code=manifest['code'], storage=storage, timeline=timeline,
                          seed=config['seed'], temporal_protocol='P1_predict_then_observe_H9',
                          rgb_protocol='clip(float32 * 255, 0, 255).astype(uint8); MSE on uint8/255',
                          privileged_current_ae=True, privileged_frame0_excluded=True,
                          operation_counts={k: adapter.counts[k]-counts.get(k, 0) for k in adapter.counts},
                          elapsed_seconds=time.perf_counter()-started, **runtime())
            write_json(target/'run.json', record)
            write_json(target/'completion.json', dict(status='completed', artifacts={
                name: sha256(target/name) for name in ['arrays.npz', 'run.json']}))
            write_json(target/'status.json', dict(status='completed', **runtime()))
            completed.append(case)
            write_json(root/'worker.json', dict(status='running', completed=completed, **runtime()))
            print('COMPLETED', case, flush=True)
    final_state = tensor_digest(adapter.model)
    assert final_state == original_state, 'Pretrained parameters or buffers changed during inference'
    write_json(root/'worker.json', dict(status='completed', completed=completed,
               state_digest_before=original_state, state_digest_after=final_state,
               all_pretrained_parameters_and_buffers_unchanged=True, **runtime()))


def load_arrays(root, case):
    root = Path(root); target = root/'runs'/case
    completion = read_json(target/'completion.json')
    assert completion['status'] == 'completed'
    assert all(sha256(target/name) == digest for name, digest in completion['artifacts'].items())
    record = read_json(target/'run.json')
    with np.load(target/'arrays.npz') as archive:
        arrays = {key: archive[key].copy() for key in archive.files}
    if record['storage']['format'] == 'full':
        return arrays
    baseline_case = record['storage']['baseline_case']
    assert sha256(root/'runs'/baseline_case/'arrays.npz') == record['storage']['baseline_sha256']
    baseline = load_arrays(root, baseline_case)
    for key in ['predicted_rgb', 'latent', 'current_ae_rgb']:
        baseline[key] = unpack_patch(baseline[key], arrays[key+'_indices'], arrays[key+'_values'])
    return baseline


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p = sub.add_parser('plan'); p.add_argument('--config', required=True); p.add_argument('--output', required=True)
    p = sub.add_parser('run'); p.add_argument('--manifest', required=True)
    args = parser.parse_args()
    if args.command == 'plan': plan(args.config, args.output)
    else: run(args.manifest)


if __name__ == '__main__':
    main()
