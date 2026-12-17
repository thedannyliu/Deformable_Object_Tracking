"""DiTallTracker (or a locally trained plain AllTracker) on one frozen benchmark clip.

Same contract and inference path as the published AllTracker row (run_rgb_tracker.alltracker):
RGB resized to the setting's `width` (EVAL_SETTINGS in core/extra_models.py: 512 = bilinear 2x
upsampling of the 256x256 clips, 256 = native), dense forward pass, flow and visibility*confidence
bilinearly sampled at the exact frozen query coordinates, visible where the product >= 0.6.
Runs inside the ditalltracker conda env; the worker launches it with that env's python.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

import cv2
import numpy as np
import torch
import torch.nn.functional as F

from tracking_benchmark.core.extra_models import load_extra_models, config_path
from tracking_benchmark.core.geometry_bridge import resize_matrix, transform_uv
from tracking_benchmark.core.query_timeline import common_query_start, restore_timeline

ROOT = Path(__file__).resolve().parents[2]
MODEL_ROOT = ROOT / 'models/DiTallTracker'


def file_sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 22), b''):
            h.update(chunk)
    return h.hexdigest()


def resolve_checkpoint(path):
    path = Path(path)
    if path.is_dir():
        found = sorted(path.glob('model-*.pth'))  # zero-padded step numbers, as in eval_ditalltracker.py
        assert found, f'No model-*.pth in {path}'
        path = found[-1]
    assert path.is_file(), f'Checkpoint not found: {path}'
    return path


def load_model(spec):
    """eval_ditalltracker.load_model, plus an explicit record of where the LoRA weights came from."""
    sys.path.insert(0, str(MODEL_ROOT))
    from nets.alltracker import Net
    checkpoint = resolve_checkpoint(spec['checkpoint'])
    state = torch.load(checkpoint, map_location='cpu', weights_only=False)['model']
    info = dict(checkpoint=str(checkpoint), checkpoint_sha256=file_sha(checkpoint))
    if any('convc1_dit' in k for k in state):
        from ditalltracker.net import DiTAllTracker
        assert spec['cogvideox'], 'DiTAllTracker checkpoint: set "cogvideox" in the model config'
        model = DiTAllTracker(spec['cogvideox'], spec['lora'])
        model.load_weights(state)  # strict for everything except the frozen CogVideoX weights
        lora_keys = sum('lora_' in k for k in state)
        info.update(architecture='DiTAllTracker', cogvideox=spec['cogvideox'], lora_file=spec['lora'],
                    lora_file_sha256=file_sha(spec['lora']) if spec['lora'] else None,
                    checkpoint_lora_tensors=lora_keys,
                    lora_source=('checkpoint' if lora_keys else 'lora file' if spec['lora'] else
                                 'none: LoRA at initialisation, i.e. base CogVideoX features'))
    else:
        model = Net(16)
        model.load_state_dict(state, strict=True)
        info.update(architecture='AllTracker Net(16)')
    del state
    return model.cuda().eval(), info


def track(model, rgb, q, width, iters, threshold):
    """rgb: T,H,W,3 uint8 from the common query frame; q: N,3 [t,x,y]. Mirrors run_rgb_tracker.alltracker."""
    T, H, W, _ = rgb.shape
    w = width; h = round(H * w / W / 16) * 16  # the DiT patchifies 8x-downsampled latents by 2
    a = resize_matrix([W, H], [w, h]); uv = transform_uv(q[:, 1:], a).astype(np.float32)
    video = np.stack([cv2.resize(np.asarray(f), (w, h), interpolation=cv2.INTER_LINEAR) for f in rgb])
    tensor = torch.from_numpy(video).permute(0, 3, 1, 2)[None].float().cuda()
    torch.cuda.synchronize(); start = time.perf_counter()
    with torch.no_grad():
        # DiTAllTracker.forward_sliding is its full forward (frame 0 stays in every DiT chunk);
        # for plain AllTracker this is the official sliding-window path used for the published row.
        flows, visconf, _, _ = model.forward_sliding(tensor, iters=iters, sw=None, is_training=False)
    torch.cuda.synchronize(); forward_seconds = time.perf_counter() - start
    assert flows.shape == (1, T, 2, h, w) and visconf.shape == flows.shape, (flows.shape, visconf.shape)
    grid = torch.from_numpy(uv / [w - 1, h - 1] * 2 - 1).float()[None, :, None, :]
    tracks = []; scores = []; conf_pairs = []
    for s in range(0, T, 16):
        g = grid.expand(min(16, T - s), -1, -1, -1)
        flow = F.grid_sample(flows[0, s:s + 16].float().cpu(), g, align_corners=True).squeeze(-1).permute(0, 2, 1).numpy()
        conf = F.grid_sample(visconf[0, s:s + 16].float().cpu(), g, align_corners=True).squeeze(-1).permute(0, 2, 1).numpy()
        tracks.append(transform_uv(flow + uv, np.linalg.inv(a))); scores.append(conf[..., 0] * conf[..., 1]); conf_pairs.append(conf)
    score = np.clip(np.concatenate(scores), 0, 1)
    details = dict(internal_hw=[h, w], iters=iters, visibility_threshold=threshold,
                   input_resize=(f'cv2.resize INTER_LINEAR (bilinear) {W}x{H} -> {w}x{h}' if (w, h) != (W, H)
                                 else f'none (native {W}x{H})'),
                   coordinate_mapping='resize_matrix (pixel-centre scaling, core/geometry_bridge.py); predictions '
                                      'mapped back to the clip with its inverse',
                   query_sampling='flow and visibility/confidence sampled bilinearly (grid_sample, align_corners=True) '
                                  'at the exact resized query',
                   visibility_rule='visibility * confidence >= threshold, sampled at the exact query',
                   tracking_mode='forward_sliding', forward_seconds=forward_seconds)
    return np.concatenate(tracks), score >= threshold, score, details, dict(visconf=np.concatenate(conf_pairs).astype(np.float32))


def git(*args):
    try:
        return subprocess.check_output(['git', '-C', str(ROOT), *args], text=True, stderr=subprocess.DEVNULL).strip()
    except Exception:
        return None


def main():
    models = load_extra_models()
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--model', choices=sorted(models), required=True)
    p.add_argument('--clip', required=True); p.add_argument('--queries', required=True)
    p.add_argument('--output', required=True); p.add_argument('--max-frames', type=int)
    a = p.parse_args(); spec = models[a.model]
    out = Path(a.output); out.mkdir(parents=True, exist_ok=True); assert not (out / 'predictions.npz').exists()
    inp = json.loads((Path(a.clip) / 'metadata.json').read_text()); qs = json.loads(Path(a.queries).read_text())
    rgb = np.load(Path(a.clip) / 'rgb.npy', mmap_mode='r'); rgb = rgb[:a.max_frames] if a.max_frames else rgb
    assert len(qs) > 0 and len({q['point_id'] for q in qs}) == len(qs)
    for q in qs:
        assert q['clip_id'] == inp['clip_id'] and q['protocol_id'] == inp['protocol_id'] and q['source_sha256'] == inp['source_sha256']
        assert 0 <= q['x'] < rgb.shape[2] and 0 <= q['y'] < rgb.shape[1]
    queries = np.array([[q['frame_id'], q['x'], q['y']] for q in qs], np.float32)
    query_start = common_query_start(queries, len(rgb)); local = queries.copy(); local[:, 0] -= query_start

    torch.set_num_threads(int(os.environ.get('SLURM_CPUS_PER_TASK', 8))); torch.manual_seed(0); np.random.seed(0)
    torch.cuda.reset_peak_memory_stats(); torch.cuda.synchronize(); start = time.perf_counter()
    model, model_info = load_model(spec)
    tracks, visible, score, details, extra = track(model, rgb[query_start:], local, spec['width'], spec['iters'],
                                                   spec['visibility_threshold'])
    torch.cuda.synchronize(); elapsed = time.perf_counter() - start
    assert tracks.shape == (len(rgb) - query_start, len(qs), 2) and visible.shape == score.shape == tracks.shape[:2]
    assert np.isfinite(tracks).all() and np.isfinite(score).all()

    tracks = restore_timeline(tracks, query_start, len(rgb)); visible = restore_timeline(visible, query_start, len(rgb), False)
    score = restore_timeline(score, query_start, len(rgb))
    extra = {k: restore_timeline(v, query_start, len(rgb)) for k, v in extra.items()}
    np.savez_compressed(out / 'predictions.npz', tracks=tracks.astype(np.float32), visible=visible, visibility_score=score,
                        queries=queries, point_ids=np.array([q['point_id'] for q in qs]), **extra)
    meta = dict(model=spec['label'], model_id=a.model, model_config=spec, model_config_file=str(config_path()),
                **model_info, details=details, input_metadata=inp, input_wh=[rgb.shape[2], rgb.shape[1]],
                frames_run=len(rgb), query_count=len(qs), query_start_frame=query_start,
                frames_tracked=len(rgb) - query_start,
                query_mode='fixed supplied common-frame queries; no future reference read during inference',
                query_sha256=hashlib.sha256(Path(a.queries).read_bytes()).hexdigest(),
                repo_commit=git('rev-parse', 'HEAD'),
                repo_dirty_paths=(git('status', '--porcelain', '--', 'models/DiTallTracker', 'tracking_benchmark') or '').splitlines(),
                adapter_sha256=file_sha(__file__), seed=0, gpu=torch.cuda.get_device_name(), torch=torch.__version__,
                slurm_job_id=os.environ.get('SLURM_JOB_ID'), wall_seconds=elapsed,
                timing_scope='model loading + input preparation + all inference + sparse output extraction',
                peak_gpu_allocated_gib=torch.cuda.max_memory_allocated() / 2**30,
                temporal_access=spec['temporal_access'], accuracy_status='awaiting_reference_scoring')
    (out / 'run.json').write_text(json.dumps(meta, indent=2)); (out / 'queries.json').write_text(json.dumps(qs, indent=2))
    print(json.dumps({k: meta[k] for k in ['model', 'architecture', 'lora_source', 'wall_seconds'] if k in meta}, indent=2), flush=True)


if __name__ == '__main__':
    main()
