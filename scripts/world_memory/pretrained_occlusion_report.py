"""Independent CPU readback, metrics and movies for pretrained PushT closure."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path
import subprocess

import cv2
import numpy as np

from .core import read_json, sha256, write_json
from .pretrained_occlusion import causal_support, load_arrays, observed_rgb


def t_proxy(rgb):
    masks = []
    for image in rgb:
        hsv = cv2.cvtColor(image, cv2.COLOR_RGB2HSV)
        r, g, b = image.astype(np.int16).transpose(2, 0, 1)
        mask = ((hsv[:, :, 0] >= 140) & (hsv[:, :, 0] <= 179)
                & (hsv[:, :, 1] >= 45) & (hsv[:, :, 2] >= 60)
                & (r-g >= 20) & (b-g >= 15)).astype(np.uint8)
        mask[:8] = 0; mask[118:] = 0; mask[:, :4] = 0; mask[:, 124:] = 0
        n, labels, stats, _ = cv2.connectedComponentsWithStats(mask, 8)
        keep = [i for i in range(1, n) if stats[i, cv2.CC_STAT_AREA] >= 20]
        mask = np.isin(labels, keep).astype(np.uint8)
        masks.append(cv2.dilate(mask, np.ones((3, 3), np.uint8)).astype(bool))
    return np.asarray(masks)


def mse(prediction, reference, frames, pixel_mask=None):
    error = (prediction[frames].astype(np.float64)/255-reference[frames].astype(np.float64)/255)**2
    if pixel_mask is not None:
        error = error[:, pixel_mask] if pixel_mask.ndim == 2 else error[pixel_mask[frames]]
    if error.size == 0:
        raise ValueError('Undefined scoring denominator')
    return float(error.mean())


def decode_check(path, frames, size):
    cap = cv2.VideoCapture(str(path)); count = 0
    while True:
        ok, image = cap.read()
        if not ok: break
        assert image.shape[:2] == (size[1], size[0])
        count += 1
    cap.release()
    assert count == frames
    return dict(path=path.name, sha256=sha256(path), decoded_frames=count, size=list(size))


def causal_movie(path, arrays, observed, reference, timestamps, source, condition, ffmpeg):
    n = source['frames']; size = (1536, 468)
    command = [ffmpeg, '-v', 'error', '-nostdin', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', f'{size[0]}x{size[1]}', '-r', '10', '-i', '-', '-an', '-c:v', 'libx264',
               '-crf', '23', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(path)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        for t in range(1, n):
            ids = list(range(max(0, t-9), t)); history = np.full((384, 384, 3), 225, np.uint8)
            for j, frame in enumerate(ids, 9-len(ids)):
                x = j % 3 * 128; y = j // 3 * 128
                tile = observed[frame].copy()
                cv2.rectangle(tile, (0, 0), (127, 16), (248, 248, 248), -1)
                cv2.putText(tile, f'INPUT f{frame}', (3, 12), cv2.FONT_HERSHEY_SIMPLEX, .36, (20, 20, 20), 1)
                history[y:y+128, x:x+128] = tile
            canvas = np.full((468, 1536, 3), 248, np.uint8)
            panels = [history, arrays['predicted_rgb'][t], reference[t], observed[t]]
            titles = [f'INPUT: RGB f{ids[0]}..f{ids[-1]}', f'OUTPUT: predict f{t}',
                      f'GT f{t}: comparison only', f'OBS f{t}: injected AFTER output']
            for col, (panel, title) in enumerate(zip(panels, titles)):
                x = col*384
                canvas[30:414, x:x+384] = cv2.resize(panel, (384, 384), interpolation=cv2.INTER_NEAREST)
                cv2.putText(canvas, title, (x+5, 20), cv2.FONT_HERSHEY_SIMPLEX, .43, (20, 20, 20), 1)
            phase = 'MASK ACTIVE' if 40 <= t < 64 else ('FIRST REVEAL (not yet input)' if t == 64 else 'CLEAR OBS')
            line = f'episode{source["episode"]} / {condition} / f{t} / source t={timestamps[t]-timestamps[0]:.2f}s / {phase}'
            cv2.putText(canvas, line, (6, 435), cv2.FONT_HERSHEY_SIMPLEX, .43, (20, 20, 20), 1)
            cv2.putText(canvas, 'Official frozen PushT weights. P1 H9. Mask f40..63 only. Synthetic camera occlusion; not a physical bridge.',
                        (6, 456), cv2.FONT_HERSHEY_SIMPLEX, .43, (20, 20, 20), 1)
            process.stdin.write(canvas.tobytes())
            if t in [52, 64]:
                cv2.imwrite(str(path.with_name(path.stem+f'_f{t}.png')), cv2.cvtColor(canvas, cv2.COLOR_RGB2BGR))
    finally:
        process.stdin.close(); status = process.wait()
    assert status == 0
    return decode_check(path, n-1, size)


def analyze(manifest_path, output, ffmpeg):
    from .data import load_episode
    from .partial_occlusion import movie
    manifest_path = Path(manifest_path).resolve(); root = manifest_path.parent
    manifest = read_json(manifest_path); config = manifest['config']
    worker = read_json(root/'worker.json')
    assert worker['status'] == 'completed' and worker['all_pretrained_parameters_and_buffers_unchanged']
    assert worker['state_digest_before'] == worker['state_digest_after']
    job_id = str(worker['slurm_job_id'])
    accounting_command = ['sacct', '-j', job_id, '-X', '--noheader', '--parsable2', '--format=JobID,State,ExitCode,Elapsed,AllocTRES']
    accounting = subprocess.check_output(accounting_command, text=True)
    matching = [line.split('|') for line in accounting.splitlines() if line.split('|')[0] == job_id]
    assert len(matching) == 1 and matching[0][1:3] == ['COMPLETED', '0:0']
    output = Path(output); output.mkdir(parents=True, exist_ok=False)
    rows = []; videos = []; source_coverage = []; check_count = 0
    for source in config['sources']:
        ep = load_episode('pusht', source['episode']); n = source['frames']; rgb = ep.rgb[:n]
        assert ep.metadata == manifest['sources'][str(source['episode'])]
        clean = load_arrays(root, f"episode{source['episode']}_clean")
        proxy = t_proxy(rgb); denominator = proxy.sum((1, 2)); assert np.all(denominator >= 20)
        methods = {}
        for condition in config['conditions']:
            case = f"episode{source['episode']}_{condition}"
            arrays = load_arrays(root, case); record = read_json(root/'runs'/case/'run.json')
            methods[condition] = arrays
            assert record['model']['checkpoint_sha256'] == manifest['models']['checkpoints/best.ckpt']
            assert record['model']['config_sha256'] == manifest['models']['.hydra/config.yaml']
            assert record['model']['effective_history'] == 9 and record['model']['precision'] == 'float32; TF32 disabled'
            assert record['model']['missing_keys'] == []
            assert record['model']['attention_backend'] == 'torch SDPA MATH, all modules executed'
            assert record['slurm_job_id'] == job_id and record['source'] == ep.metadata
            assert np.array_equal(arrays['source_frame_ids'], ep.source_frames[:n])
            assert np.array_equal(arrays['timestamps'], ep.timestamps[:n])
            assert np.array_equal(arrays['conditioning'], ep.conditioning[:n])
            assert arrays['conditioning'].shape == (n, 4)
            assert arrays['latent'].dtype == np.float32 and np.isfinite(arrays['latent']).all()
            for key in ['predicted_rgb', 'current_ae_rgb']:
                assert arrays[key].shape == rgb.shape and arrays[key].dtype == np.uint8
            counts = record['operation_counts']
            assert counts['encoder'] == n and counts['dynamics'] == n-1
            assert counts['decoder'] == 3*(2*n-1) and counts['attention'] > 0
            assert len(record['timeline']) == n-1
            for t, trace in enumerate(record['timeline'], 1):
                assert trace == dict(prediction_frame=t, history_frames=list(range(max(0, t-9), t)),
                                     conditioning_frames=list(range(max(0, t-9), t+1)),
                                     observation_encoded_after_prediction=t)
                check_count += 1
            observed = observed_rgb(rgb, source, condition)
            mask = np.zeros((128, 128), bool)
            if condition != 'clean':
                x0, y0, x1, y1 = source[condition]; mask[y0:y1, x0:x1] = True
                support = set(causal_support(source, 9)); unchanged = [i for i in range(n) if i not in support]
                for key in ['latent', 'predicted_rgb']:
                    assert np.array_equal(arrays[key][unchanged], clean[key][unchanged]); check_count += len(unchanged)
                start, stop = source['window']
                unchanged_ae = [i for i in range(n) if not start <= i < stop]
                assert np.array_equal(arrays['current_ae_rgb'][unchanged_ae], clean['current_ae_rgb'][unchanged_ae])
                assert np.array_equal(observed[:start], rgb[:start]) and np.array_equal(observed[stop:], rgb[stop:])
                assert np.array_equal(observed[:, ~mask], rgb[:, ~mask])
                coverage = (proxy[start:stop] & mask).sum((1, 2))/denominator[start:stop]
                if condition == 'full': assert np.all(coverage == 1)
                else: assert np.all((coverage > 0) & (coverage < 1))
                source_coverage.append(dict(episode=source['episode'], condition=condition,
                    frames=list(range(start, stop)), proxy_pixels=denominator[start:stop].tolist(),
                    occluded_fraction=coverage.tolist(), human_source_review='all24frames; not pixel GT'))
            phases = dict(pre_occlusion=list(range(1, 40)), first_mask_observation=[40], masked_affected=list(range(41, 64)),
                          first_reappearance=[64], reappearance_before_washout=list(range(64, 73)),
                          after_washout=list(range(73, n)), all_prediction_frames=list(range(1, n)))
            for phase, ids in phases.items():
                row = dict(case=case, episode=source['episode'], condition=condition, phase=phase,
                           frames=len(ids), frame_first=ids[0], frame_last=ids[-1])
                for label, key in [('forecast', 'predicted_rgb'), ('privileged_current_ae', 'current_ae_rgb')]:
                    pred = arrays[key]
                    row[label+'_mse_clean_full'] = mse(pred, rgb, ids)
                    row[label+'_mse_observed_full'] = mse(pred, observed, ids)
                    row[label+'_mse_clean_outside_roi'] = mse(pred, rgb, ids, ~mask)
                    row[label+'_clean_control_same_roi_mse'] = mse(clean[key], rgb, ids, ~mask)
                    row[label+'_mse_clean_T_proxy'] = mse(pred, rgb, ids, proxy)
                rows.append(row)
            np.savez_compressed(output/(case+'_metrics.npz'), source_frame_ids=np.arange(n),
                forecast_mse_clean=((arrays['predicted_rgb'].astype(float)/255-rgb/255)**2).mean((1, 2, 3)),
                current_ae_mse_clean=((arrays['current_ae_rgb'].astype(float)/255-rgb/255)**2).mean((1, 2, 3)))
            videos.append(causal_movie(output/(case+'_causal.mp4'), arrays, observed, rgb,
                                       ep.timestamps[:n], source, condition, ffmpeg))
        panels = [rgb]+[methods[c]['predicted_rgb'] for c in config['conditions']]
        path = output/f"episode{source['episode']}_all_predictions.mp4"
        movie(path, panels, ['GT reference', 'P1 CLEAN', 'P1 PARTIAL (f40..63)', 'P1 FULL (f40..63)'],
              np.arange(n), ep.timestamps[:n], 10, ffmpeg, 'Official weights; timed input mask; f0=AE; output not masked')
        videos.append(decode_check(path, n, (1536, 440)))
    with (output/'summary.csv').open('w') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig, axes = plt.subplots(2, 2, figsize=(12, 6), sharex=True)
    colors = dict(clean='#263238', partial='#dd8800', full='#8056b3')
    for index, source in enumerate(config['sources']):
        for column, (metric, label) in enumerate([('forecast_mse_clean', 'P1 forecast'),
                                                  ('current_ae_mse_clean', 'Current-image AE (privileged)')]):
            ax = axes[index, column]
            for condition in config['conditions']:
                with np.load(output/f"episode{source['episode']}_{condition}_metrics.npz") as data:
                    values = data[metric]
                ax.plot(np.arange(1, len(values)), values[1:]*1000,
                        label=condition, color=colors[condition], linewidth=1.4)
            ax.axvspan(40, 64, color='#90a4ae', alpha=.16, label='masked observations')
            ax.axvline(64, color='#546e7a', linestyle='--', linewidth=.8)
            ax.axvline(73, color='#90a4ae', linestyle=':', linewidth=.8)
            ax.set_title(f"Episode {source['episode']} / {label}", fontsize=10)
            ax.set_ylabel('Clean-reference RGB MSE x 1000')
            ax.spines[['right', 'top']].set_visible(False)
            ax.grid(alpha=.14)
            if index == 1: ax.set_xlabel('Source frame (f0 excluded)')
    axes[0, 0].legend(frameon=False, fontsize=8)
    fig.suptitle('Official frozen PushT weights; synthetic mask f40-63; reveal f64; H9 washout f73', fontsize=12)
    fig.tight_layout(); fig.savefig(output/'rgb_error_timeline.png', dpi=150); plt.close(fig)
    write_json(output/'report.json', dict(status='completed_independent_readback_and_video_decode',
        manifest_sha256=sha256(manifest_path), inference_code=manifest['code'], operator_sha256=sha256(__file__),
        job_id=job_id, accounting_command=accounting_command, actual_accounting=accounting,
        model_state_digest=worker['state_digest_after'], all_pretrained_tensors_unchanged=True,
        checked_temporal_frames_and_causal_equalities=check_count, coverage=source_coverage,
        rows=rows, videos=videos, source_count=2, sampling_seeds=[0],
        scope='Development synthetic timed camera occlusion. H9 P1. AE is privileged. No material GT or memory-capacity inference.'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', required=True); parser.add_argument('--output', required=True)
    parser.add_argument('--ffmpeg', required=True)
    args = parser.parse_args(); analyze(args.manifest, args.output, args.ffmpeg)


if __name__ == '__main__': main()
