"""Validation-only separation of GT motion, codec, one-step and open-loop failure.

AE reconstruction and teacher forcing are privileged diagnostics, never competing
memory methods. Original prediction caches/checkpoints are read-only.
"""
from pathlib import Path
import gc

import numpy as np
import torch

from .core import ROOT, code_version, read_json, runtime, sha256, write_json
from .forecast import native_forecast, read_forecast_inputs
from .iws import IWSAdapter
from .sim_evaluate import color_mask
from .visual_review import _h264, _tile


def validation_sources(manifest, kind):
    """Selection depends only on split/regime/seed, never predictions or motion."""
    return [min((s for s in manifest['sources'] if s['kind'] == kind
                 and s['split'] == 'val' and s['regime'] == regime),
                key=lambda s: s['seed']) for regime in ['static', 'moving', 'contact']]


def diagnostic_options(config):
    options = config.get('foundation_check', {})
    conditions = options.get('conditions', ['clean', 'occlusion'])
    lengths = options.get('lengths', [0, 18])
    if not conditions or len(set(conditions)) != len(conditions) or not set(conditions) <= {'clean', 'occlusion'}:
        raise ValueError('Invalid or duplicate foundation conditions')
    if not lengths or len(set(lengths)) != len(lengths) or any(type(n) is not int or not 0 <= n <= 64 for n in lengths):
        raise ValueError('Invalid or duplicate foundation lengths')
    return conditions, lengths, options.get('checkpoints', {})


def observed_sequence(clean, length):
    assert clean.shape == (96, 128, 128, 3) and clean.dtype == np.uint8
    result = clean.copy()
    result[32:32+length, 8:120, 8:120] = 127
    return result


@torch.no_grad()
def teacher_forced(adapter, observed_latents, controls, sampling_seed=0):
    """Only actual previous9 encodings enter step(t); current target is excluded."""
    assert len(observed_latents) == 96 and controls.shape == (96, 7)
    predictions = []
    for frame in range(32, 96):
        history = observed_latents[frame-9:frame][None]
        z = adapter.step(history, controls[frame-9:frame+1], sampling_seed, frame)
        predictions.append(z[0, 0].detach().cpu().numpy())
    return np.asarray(predictions)


def _iou(prediction, target):
    union = np.count_nonzero(prediction | target, axis=(1, 2))
    overlap = np.count_nonzero(prediction & target, axis=(1, 2))
    return np.divide(overlap, union, out=np.ones(len(union)), where=union > 0)


def tool_color(image):
    """Orange-color diagnostic, not independently labelled tool segmentation."""
    r, g, b = np.moveaxis(np.asarray(image, dtype=float)/255, -1, 0)
    return (r > .5) & (g > .2) & (g < .8) & (b < .3) & (r > 1.15*g)


def image_metrics(prediction, target, object_mask, kind):
    assert prediction.shape == target.shape == (64, 128, 128, 3)
    squared = ((prediction.astype(float)-target)/255)**2
    foreground = color_mask(prediction.astype(float)/255, kind)
    tools = tool_color(target)
    def masked_mse(mask):
        return [float(squared[t][mask[t]].mean()) if mask[t].any() else None
                for t in range(64)]
    return dict(rgb_mse=squared.mean((1, 2, 3)).tolist(),
                object_iou=_iou(foreground, object_mask).tolist(),
                object_mse=masked_mse(object_mask), tool_color_mse=masked_mse(tools),
                tool_color_iou=_iou(tool_color(prediction), tools).tolist(),
                object_pixels=object_mask.sum((1, 2)).tolist(),
                tool_color_pixels=tools.sum((1, 2)).tolist())


def physical_metrics(source):
    """GT evaluation only, called after model arrays are written."""
    with np.load(Path(source['output'])/'episode.npz') as data:
        xyz = data['material_positions_3d'][:96]
        uv = data['projected_points_2d'][:96]
        contacts = data['contact_count'][:96]
    pair = np.linalg.norm(xyz[:, :, None]-xyz[:, None, :], axis=-1)
    upper = np.triu_indices(xyz.shape[1], 1)
    deformation = np.abs(pair[32:]-pair[31])[:, upper[0], upper[1]].mean(1)
    return dict(displacement31_to50_m=float(np.linalg.norm(xyz[50]-xyz[31], axis=-1).mean()),
                displacement31_to95_m=float(np.linalg.norm(xyz[95]-xyz[31], axis=-1).mean()),
                displacement31_to50_pixels=float(np.linalg.norm(uv[50]-uv[31], axis=-1).mean()),
                displacement31_to95_pixels=float(np.linalg.norm(uv[95]-uv[31], axis=-1).mean()),
                maximum_mean_pair_distance_change_after31_m=float(deformation.max()),
                contact_frames=np.flatnonzero(contacts > 0).tolist(),
                contact_frames32_49=int(np.count_nonzero(contacts[32:50])))


def diagnose(config_path, output, kind, ffmpeg):
    config = read_json(config_path)
    setting = config['cohorts'][kind]
    conditions, lengths, checkpoints = diagnostic_options(config)
    manifest_path = ROOT/setting['dataset_manifest']
    sources = validation_sources(read_json(manifest_path), kind)
    output = Path(output)/kind
    output.mkdir(parents=True, exist_ok=False)
    ffmpeg = Path(ffmpeg).resolve()
    report = dict(status='running', kind=kind, selection=sources, training_seed=0,
                  sampling_seed=0, target_frames=list(range(32, 96)), conditions=conditions, lengths=lengths,
                  expected_cases=len(sources)*len(conditions)*len(lengths), cases=[],
                  manifest_sha256=sha256(manifest_path), config_sha256=sha256(config_path),
                  ffmpeg_sha256=sha256(ffmpeg), code=code_version(), **runtime(),
                  protocol='Validation-only foundation diagnosis; no fitting/test access. AE sees current actual RGB. Teacher-forcing sees previous actual RGB including post-prefix frames. Both privileged controls, not memory methods. Native sees only23..31. Same actions and per-frame random streams; fixed mask18 uses announced bit. Quantitative arrays precede lossy previews. No memory-capacity claim.')
    write_json(output/'report.json', report)
    try:
        for condition in conditions:
            replacement = checkpoints.get(kind, {}).get(condition)
            checkpoint = ROOT/Path(setting['training_manifest']).parent/kind/f'seed0/{condition}/attempt01/final.ckpt'
            if replacement:
                checkpoint = ROOT/replacement['path']
                assert sha256(checkpoint) == replacement['sha256'], 'Explicit checkpoint changed'
            adapter = IWSAdapter(f'sim_{kind}_{condition}', checkpoint=checkpoint)
            for source in sources:
                folder = Path(source['output'])
                meta = read_json(folder/'metadata.json')
                assert sha256(folder/'episode.npz') == meta['episode_sha256']
                with np.load(folder/'episode.npz') as data:
                    clean = data['rgb_clean'][:96].copy()
                for length in lengths:
                    target = output/condition/f'seed{source["seed"]}'/f'L{length}'
                    target.mkdir(parents=True, exist_ok=False)
                    observed = observed_sequence(clean, length)
                    inputs = read_forecast_inputs(folder, length)
                    before = dict(adapter.counts)
                    # All current observations are encoded only for privileged controls.
                    encoded = torch.stack([adapter.encode(image)[0] for image in observed])
                    tf = teacher_forced(adapter, encoded, inputs.controls)
                    native, _ = native_forecast(adapter, inputs)
                    np.testing.assert_array_equal(tf[0], native[0])
                    ae = encoded[32:].detach().cpu().numpy()
                    values = dict(ae=ae, teacher_forced=tf, native=native)
                    images = {}
                    for name, latents in values.items():
                        images[name] = np.stack([np.clip(adapter.decode(torch.from_numpy(z)[None].to(adapter.device), 0, frame)*255,
                                                       0, 255).astype(np.uint8)
                                                 for frame, z in zip(range(32, 96), latents)])
                    counts = {key: adapter.counts[key]-before.get(key, 0) for key in adapter.counts}
                    assert counts == dict(encoder=105, dynamics=128, attention=1408, decoder=576), counts
                    np.savez_compressed(target/'predictions.npz', source_frame_ids=np.arange(32, 96),
                                        **{name+'_latents': value for name, value in values.items()},
                                        **{name+'_rgb': value for name, value in images.items()})
                    # Physical references are read only after prediction arrays are saved.
                    with np.load(folder/'episode.npz') as data:
                        mask = data['object_mask'][32:96].copy()
                    mask[:length, 8:120, 8:120] = False
                    metrics = {name: image_metrics(image, observed[32:], mask, kind) for name, image in images.items()}
                    for name, value in values.items():
                        metrics[name]['observed_latent_mse'] = ((value-ae)**2).mean((1, 2, 3)).tolist()
                    def frames():
                        for t, frame in enumerate(range(32, 96)):
                            panels = [_tile(observed[frame], f'GT / f{frame}', 'Evaluator reference'),
                                      _tile(images['ae'][t], f'AE / f{frame}', 'PRIVILEGED: current actual RGB'),
                                      _tile(images['teacher_forced'][t], f'One-step / f{frame}', 'PRIVILEGED: actual past9 RGB'),
                                      _tile(images['native'][t], f'Open-loop / f{frame}', 'Only actual prefix23..31')]
                            yield np.concatenate(panels, axis=1)
                    video = _h264(target/'comparison.mp4', frames(), ffmpeg)
                    case = dict(source=source, source_sha256=meta['episode_sha256'], point_ids=meta['point_ids'],
                                condition=condition, length=length, model=adapter.metadata, operation_counts=counts,
                                first_step_tf_native_exact=True, per_frame=metrics, physical=physical_metrics(source),
                                video=video, predictions_sha256=sha256(target/'predictions.npz'), **runtime())
                    write_json(target/'scores.json', case)
                    write_json(target/'completion.json', dict(status='completed', artifacts={name: sha256(target/name)
                               for name in ['scores.json', 'predictions.npz', 'comparison.mp4']}))
                    report['cases'].append(dict(source=source, condition=condition, length=length,
                                                path=str(target), completion_sha256=sha256(target/'completion.json')))
                    write_json(output/'report.json', report)
                    print('FOUNDATION', kind, condition, source['seed'], length, flush=True)
                    del encoded, tf, native, ae, values, images
                del clean
            del adapter
            gc.collect()
            torch.cuda.empty_cache()
        assert len(report['cases']) == report['expected_cases']
        report['status'] = 'completed'
        write_json(output/'report.json', report)
    except Exception as error:
        write_json(output/'FAILED.json', dict(error=repr(error), **runtime()))
        raise
