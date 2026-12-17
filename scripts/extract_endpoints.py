"""Export released DiTracker trajectories for one target and its fixed support queries."""
import argparse
from functools import partial
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tracking_benchmark.core.io import sha, write_json
from tracking_benchmark.core.query_timeline import common_query_start

PINNED_REVISION = '54fe2978e94300ad1c0f4ede7e4fad0f4d317327'

LORA_WEIGHT_NAME = 'pytorch_lora_weights.safetensors'


def build_offline_model(builder, config):
    pipeline = builder.CogVideoXPipeline
    # The released builder passes only the directory. Diffusers disables
    # filename discovery when HF_HUB_OFFLINE is set, even for local files.
    load_lora = partial(pipeline.lora_state_dict, weight_name=LORA_WEIGHT_NAME,
                        local_files_only=True, use_safetensors=True)
    with patch.object(pipeline, 'lora_state_dict', load_lora):
        return builder.build_dit_cotracker(config)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--clip', type=Path, action='append', required=True)
    parser.add_argument('--output', type=Path, action='append', required=True)
    parser.add_argument('--model-path', type=Path, required=True)
    args = parser.parse_args()
    if len(args.clip) != len(args.output) or len(set(args.output)) != len(args.output):
        parser.error('Supply one distinct --output for each --clip')
    if any(path.exists() for path in args.output):
        parser.error('Use fresh endpoint output directories')
    repo = ROOT / 'external/DiTracker'
    commit = subprocess.check_output(['git', '-C', str(repo), 'rev-parse', 'HEAD'], text=True).strip()
    if commit != PINNED_REVISION or not args.model_path.is_dir():
        parser.error('Expected the pinned DiTracker checkout and local CogVideoX snapshot')
    sys.path[:0] = [str(repo), str(repo / 'diffusers/src')]
    import torch
    from cotracker.models import build_cotracker
    from cotracker.models.evaluation_predictor import EvaluationPredictor

    weights = repo / 'checkpoint'
    cfg = SimpleNamespace(model_stride=4, corr_radius=3, corr_levels=4, sliding_window_len=60,
        num_virtual_tracks=64, model_resolution=(480, 720), linear_layer_for_vis_conf=True,
        latent_dim=64, model_path=str(args.model_path), layer_hook=17, head_hook=2,
        cost_softmax=True, resnet_fuse_mode='concat', lora_rank=128, lora_alpha=64,
        checkpoint=str(weights))
    torch.manual_seed(0)
    with torch.inference_mode():
        predictor = EvaluationPredictor(build_offline_model(build_cotracker, cfg), interp_shape=cfg.model_resolution,
            single_point=False, grid_size=0, n_iters=6).eval().cuda()
    weight_hashes = {name: sha(weights / name) for name in ('model.pth', LORA_WEIGHT_NAME)}
    for clip, output in zip(args.clip, args.output):
        export_clip(clip, output, predictor, commit, weight_hashes, args.model_path)


def export_clip(clip, output, predictor, commit, weight_hashes, model_path):
    import torch

    rgb = np.load(clip / 'rgb.npy', mmap_mode='r')
    query_path = clip / 'queries.json'
    qs = json.loads(query_path.read_text())
    queries = np.array([[q['frame_id'], q['x'], q['y']] for q in qs], np.float32)
    start = common_query_start(queries, len(rgb))
    queries[:, 0] = 0
    torch.manual_seed(0)
    with torch.inference_mode(), torch.autocast(device_type='cuda', dtype=torch.bfloat16):
        video = torch.from_numpy(rgb[start:].copy()).permute(0, 3, 1, 2)[None].float().cuda()
        tracks, scores = predictor(video, torch.from_numpy(queries)[None].cuda())
    output.mkdir(parents=True, exist_ok=False)
    path = output / 'endpoints.npz'
    np.savez_compressed(path, tracks=tracks[0].float().cpu().numpy(), scores=scores[0].float().cpu().numpy())
    write_json(output / 'manifest.json', dict(schema='dit-endpoints-v1', start=start,
        rgb_sha256=sha(clip / 'rgb.npy'), query_sha256=sha(query_path), endpoints_sha256=sha(path),
        point_ids=[str(q['point_id']) for q in qs], ditracker_commit=commit,
        weights=weight_hashes,
        model_path=str(model_path), visibility_threshold=0.5))


if __name__ == '__main__':
    main()
