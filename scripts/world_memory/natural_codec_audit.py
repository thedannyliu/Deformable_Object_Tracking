"""Read-only codec closure: reproduce scores and calibrate on real source RGB.

No fitting, inference or threshold changes. The original blue-color gate is
retained; source self-calibration and geometry-ROI RGB errors are diagnostics.
"""
from pathlib import Path
import argparse
import csv

import cv2
import numpy as np

from .core import ROOT, read_json, write_json, sha256, code_version, runtime
from .slurm_audit import completed_accounting


def blue_readout(rgb):
    red, green, blue = np.moveaxis(rgb.astype(np.float64)/255, -1, 0)
    return (blue-red > .10) & (blue-green > .08)


def orange_readout(rgb):
    red, green, blue = np.moveaxis(rgb.astype(np.float64)/255, -1, 0)
    return (red > .5) & (green > .2) & (green < .8) & (blue < .3) & (red > 1.15*green)


def scores(target, estimate, minimum):
    area = target.sum((1, 2)); count = estimate.sum((1, 2))
    overlap = (target & estimate).sum((1, 2)); union = (target | estimate).sum((1, 2))
    valid = area >= minimum; absent = area == 0
    iou = [float(a/b) if b else None for a, b in zip(overlap, union)]
    return dict(target_pixels=area.tolist(), predicted_pixels=count.tolist(), eligible=valid.tolist(),
                iou=iou, mean_iou=float(np.mean([iou[i] for i in np.flatnonzero(valid)])) if valid.any() else None,
                eligible_frames=int(valid.sum()), absent_frames=int(absent.sum()),
                absent_false_positive_pixels=float(count[absent].mean()) if absent.any() else None)


def geometry_rgb_mse(prediction, reference, mask, minimum):
    """Equal-weight eligible frame mean; empty/too-small references excluded."""
    eligible = mask.sum((1, 2)) >= minimum
    errors = ((prediction.astype(np.float64)-reference)/255)**2
    values = [float(errors[t][mask[t]].mean()) for t in np.flatnonzero(eligible)]
    if not values: return None
    return float(np.mean(values))


def validate_codec_operations(counts, attention_modules, frames):
    assert counts['encoder'] == frames and counts['decoder'] == 3*frames
    assert counts.get('dynamics',0) == 0
    # IWSAdapter's named Attention/LinearAttention hooks all belong to dynamics.
    # Codec-only calls must not execute them. This counter does not instrument
    # the decoder's differently named internal attention implementation.
    assert attention_modules and all(name.startswith('dynamics.') for name in attention_modules)
    assert counts.get('attention',0) == 0


def audit(input_path, output):
    import torch
    input_path = Path(input_path); report = read_json(input_path/'report.json')
    assert report['status'] == 'completed_natural_codec_validation'
    config = report['config']; settings = config['evaluation']
    accounting = completed_accounting(report)
    dataset_path = ROOT/config['dataset_manifest']; dataset = read_json(dataset_path)
    assert sha256(dataset_path) == report['dataset_manifest_sha256']
    sources = [s for s in dataset['sources'] if s['split'] == 'val']
    assert sorted(s['seed'] for s in sources) == list(range(43000, 43016))
    assert {s['seed'] for s in dataset['sources'] if s['split'] == 'train'} == set(range(42000, 42064))
    assert len(report['sources']) == 32
    fit = ROOT/config['training_output']; status = read_json(fit/'status.json')
    specification = read_json(fit/'specification.json'); curve = read_json(fit/'training_curve.json')
    assert status['status'] == 'completed' and status['steps'] == 3000 and specification['decoder_only']
    assert [r['step'] for r in curve['rows']] == list(range(50, 3001, 50))
    fit_accounting = completed_accounting(status)
    baseline = ROOT/config['baseline_checkpoint']; adapted = fit/'final.ckpt'
    assert sha256(baseline) == config['baseline_checkpoint_sha256']
    assert sha256(adapted) == status['checkpoint_sha256']
    initial = torch.load(baseline, map_location='cpu', weights_only=False)
    final = torch.load(adapted, map_location='cpu', weights_only=False)
    assert final['global_step'] == 3000
    left, right = initial['state_dict'], final['state_dict']
    encoder = [k for k in left if k.startswith('encoder.')]
    assert encoder and set(encoder) == {k for k in right if k.startswith('encoder.')}
    assert all(torch.equal(left[k], right[k]) for k in encoder)
    changed_decoder = sum(not torch.equal(left[k], right[k]) for k in left if k.startswith('decoder.'))
    assert changed_decoder > 0
    del initial, final, left, right
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    result = dict(status='running', source_report=str(input_path/'report.json'),
                  source_report_sha256=sha256(input_path/'report.json'), validation_accounting=accounting,
                  training_accounting=fit_accounting, checkpoint_global_step=3000,
                  exact_encoder_state_tensors=len(encoder), changed_decoder_tensors=changed_decoder,
                  checkpoint_sha256=status['checkpoint_sha256'], sources=[], model_forward_passes_in_this_audit=0,
                  attention_counter_scope='Named adapter hooks are dynamics-only; zero expected for codec. Decoder internals not separately instrumented by this counter.',
                  original_gate_retained={k:v['validation_gate_passed'] for k,v in report['models'].items()},
                  code=code_version(), **runtime())
    rows = []; videos = []; latent_frames = 0
    for source in sorted(sources, key=lambda s:s['seed']):
        seed = source['seed']; folder = Path(source['output'])
        meta = read_json(folder/'metadata.json')
        assert sha256(folder/'episode.npz') == meta['episode_sha256']
        assert sha256(meta['source_trajectory']) == meta['source_trajectory_sha256']
        with np.load(folder/'episode.npz') as data:
            assert set(data.files) == {'rgb_observed','robot_actions','source_frame_ids','timestamps'}
            rgb = data['rgb_observed'].copy(); ids = data['source_frame_ids'].copy()
        assert rgb.shape == (160,128,128,3) and rgb.dtype == np.uint8
        reference_path = input_path/f'seed{seed}'/'reference.npz'
        with np.load(reference_path) as data:
            obj = data['object_mask'].copy(); tool = data['tool_mask'].copy()
            assert np.array_equal(data['source_frame_ids'], ids)
        images = dict(source_gt=rgb); reference_latents = None
        for label in ['baseline', 'decoder_only']:
            original = next(r for r in report['sources'] if (r['seed'],r['label']) == (seed,label))
            target = input_path/f'seed{seed}'/label
            assert sha256(target/'codec.npz') == original['codec_sha256']
            assert sha256(reference_path) == original['reference_sha256']
            assert original['source_episode_sha256'] == meta['episode_sha256']
            with np.load(target/'codec.npz') as data:
                predicted = data['reconstruction_rgb'].copy(); latents = data['current_latents'].copy()
                assert np.array_equal(data['source_frame_ids'], ids)
            assert predicted.shape == rgb.shape and predicted.dtype == np.uint8
            assert latents.dtype == np.float32 and np.isfinite(latents).all()
            if reference_latents is None: reference_latents = latents
            else:
                assert np.array_equal(reference_latents, latents); latent_frames += len(ids)
            counts = original['operation_counts']
            validate_codec_operations(counts, report['models'][label]['attention_modules'],160)
            for name, mask, estimate in [('object',obj,blue_readout(predicted)),('tool',tool,orange_readout(predicted))]:
                computed = scores(mask, estimate, settings['minimum_target_pixels'])
                assert computed == original['scores'][name], (seed,label,name)
            mse = float(np.square((predicted.astype(float)-rgb)/255).mean())
            assert abs(mse-original['rgb_mse']) < 1e-15
            path = target/'comparison.mp4'; assert sha256(path) == original['video']['sha256']
            cap = cv2.VideoCapture(str(path)); count = 0
            while True:
                ok, frame = cap.read()
                if not ok: break
                assert frame.shape[:2] == (304,512); count += 1
            cap.release(); assert count == 160
            videos.append(dict(path=str(path), sha256=sha256(path), decoded_frames=count))
            images[label] = predicted
        for label, predicted in images.items():
            readout = blue_readout(predicted); obj_scores = scores(obj,readout,20)
            row = dict(seed=seed, label=label, original_blue_iou=obj_scores['mean_iou'],
                original_orange_iou=scores(tool,orange_readout(predicted),20)['mean_iou'],
                rgb_mse=float(((predicted.astype(float)-rgb)**2/255**2).mean()),
                visible_object_rgb_mse=geometry_rgb_mse(predicted,rgb,obj,20),
                visible_tool_rgb_mse=geometry_rgb_mse(predicted,rgb,tool,20),
                eligible_object_frames=obj_scores['eligible_frames'],
                blue_false_positive_pixels_per_frame=float((readout&~obj).sum((1,2)).mean()),
                source_object_pixels_per_frame=float(obj.sum((1,2)).mean()))
            rows.append(row)
        if seed in [43000,43007,43015]:
            frames = [0,52,120,159]; canvas = np.full((3*288,4*256,3),248,np.uint8)
            for i,(label,values) in enumerate(images.items()):
                for j,t in enumerate(frames):
                    x=j*256; y=i*288
                    canvas[y+24:y+280,x:x+256] = cv2.resize(values[t],(256,256),interpolation=cv2.INTER_NEAREST)
                    cv2.putText(canvas,f'{label} / f{t}',(x+4,y+18),cv2.FONT_HERSHEY_SIMPLEX,.43,(20,20,20),1)
            cv2.imwrite(str(output/f'seed{seed}_codec.png'),cv2.cvtColor(canvas,cv2.COLOR_RGB2BGR))
        result['sources'].append(dict(seed=seed, source_sha256=meta['episode_sha256'], reference_sha256=sha256(reference_path)))
        write_json(output/'report.json',result)
        print('CODEC READBACK',seed,'exact scores, latents and 2 decoded movies',flush=True)
    assert latent_frames == 2560
    with (output/'summary.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]),lineterminator='\n');writer.writeheader();writer.writerows(rows)
    metrics = ['original_blue_iou','original_orange_iou','rgb_mse','visible_object_rgb_mse','visible_tool_rgb_mse',
               'blue_false_positive_pixels_per_frame','source_object_pixels_per_frame']
    macro = {label:{key:float(np.mean([r[key] for r in rows if r['label']==label])) for key in metrics}
             for label in ['source_gt','baseline','decoder_only']}
    calibrated = (all(r['original_blue_iou'] >= settings['minimum_per_source_iou']
                      for r in rows if r['label']=='source_gt')
                  and macro['source_gt']['original_blue_iou'] >= settings['minimum_macro_iou'])
    result.update(status='completed_independent_codec_readback', rows=rows, macro=macro,
                  exact_encoder_latent_frames=latent_frames, videos=videos,summary_sha256=sha256(output/'summary.csv'),
                  original_blue_gate_calibrated_on_source=calibrated,
                  scope='Current-RGB privileged AE only. Original scores reproduced exactly, not erased. Source GT blue readout is uncalibrated; low IoU cannot establish object loss. Geometry-ROI RGB error is a post-hoc diagnostic, not a replacement admission gate. No native dynamics or memory result.')
    write_json(output/'report.json',result)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();audit(args.input,args.output)


if __name__=='__main__':main()
