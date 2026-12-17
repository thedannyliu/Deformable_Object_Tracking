"""Score the released DiTracker checkpoint on the frozen VR-Folding RGB cohort."""
from cloth_paths import CLOTH_BENCHMARK, CLOTH_EXTERNAL, CLOTH_STORAGE
import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace
# Local checkpoints resolve directly. This diffusers version requires filename guessing.
os.environ.pop("HF_HUB_OFFLINE", None)

import numpy as np
import torch

ROOT = Path(__file__).resolve().parents[1]
AUDIT = CLOTH_BENCHMARK
SHARED = CLOTH_STORAGE
DIT = CLOTH_EXTERNAL / "DiTracker"
sys.path[:0] = [str(DIT), str(DIT / "diffusers/src")]
from cotracker.models.build_cotracker import build_dit_cotracker
from cotracker.models.evaluation_predictor import EvaluationPredictor
from tracking_benchmark.evaluation.vr_official_metrics import score


def predictor():
    cfg = SimpleNamespace(model_stride=4, corr_radius=3, corr_levels=4,
        sliding_window_len=60, num_virtual_tracks=64, model_resolution=(480, 720),
        linear_layer_for_vis_conf=True, latent_dim=64,
        model_path=str(SHARED / "checkpoints/CogVideoX-2b"), layer_hook=17,
        head_hook=2, cost_softmax=True, resnet_fuse_mode="concat", lora_rank=128,
        lora_alpha=64, checkpoint=str(SHARED / "checkpoints/DiTracker"))
    model = build_dit_cotracker(cfg)
    # Check the released loader applied every supplied head and LoRA tensor.
    from safetensors.torch import load_file
    state = model.state_dict()
    head = torch.load(Path(cfg.checkpoint) / "model.pth", map_location="cpu", weights_only=True)
    for name, value in head.items():
        torch.testing.assert_close(state[name], value.to(state[name].dtype), atol=0, rtol=0)
    lora = load_file(str(Path(cfg.checkpoint) / "pytorch_lora_weights.safetensors"))
    for name, value in lora.items():
        key = "dit_fnet.transformer." + name.removeprefix("transformer.").replace(".weight", ".default.weight")
        torch.testing.assert_close(state[key], value.to(state[key].dtype), atol=0, rtol=0)
    return EvaluationPredictor(model, interp_shape=(480, 720), grid_size=5,
                              single_point=False, n_iters=6).cuda().eval()


def run(item, model, out):
    clip = AUDIT / item["path"]
    for file, key in [("rgb.npy","rgb"), ("queries.json","query"), ("gt.npz","gt"), ("metadata.json","metadata")]:
        assert hashlib.sha256((clip / file).read_bytes()).hexdigest() == item[key+"_sha256"]
    points = json.loads((clip / "queries.json").read_text())
    queries = np.array([[p["frame_id"], p["x"], p["y"]] for p in points], np.float32)
    rgb = np.load(clip / "rgb.npy")
    assert rgb.shape == (item["frames"],256,256,3) and queries.shape == (16,3) and (queries[:,0]==0).all()
    video = torch.from_numpy(rgb).permute(0,3,1,2)[None].cuda().float()
    torch.manual_seed(0)
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
        xy, prob = model(video, torch.from_numpy(queries)[None].cuda())
    tracks = xy[0].float().cpu().numpy()
    visibility = prob[0].float().cpu().numpy()
    assert tracks.shape == (len(rgb),16,2) and visibility.shape == tracks.shape[:2]
    assert np.isfinite(tracks).all() and np.isfinite(visibility).all()
    visible = visibility > 0.6
    pred = dict(tracks=tracks, visible=visible, visibility_score=visibility, queries=queries,
                point_ids=np.array([p["point_id"] for p in points]))
    metrics = score(np.load(clip / "gt.npz"), pred, queries, (256,256))
    np.savez_compressed(out / (item["clip"]+".npz"), **pred)
    row = dict(**item, metrics=metrics, gpu=torch.cuda.get_device_name(), torch=torch.__version__,
               job=os.getenv("SLURM_JOB_ID"), seed=0, visibility_threshold=0.6,
               initial_error_max=float(np.linalg.norm(tracks[0]-queries[:,1:],axis=-1).max()))
    path = out / (item["clip"]+".json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(row,indent=2,allow_nan=False))
    tmp.replace(path)
    print(item["clip"], metrics["average_jaccard"], flush=True)


if __name__ == "__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--limit", type=int)
    args=parser.parse_args()
    out=SHARED / "results/vr_ditracker_open"
    out.mkdir(parents=True, exist_ok=True)
    jobs=sorted((AUDIT/"results/vr_fair100_20261028/queue/alltracker").glob("*.json"))
    model=predictor()
    count=0
    for file in jobs:
        item=json.loads(file.read_text())
        if item["split"]!="evaluation": continue
        with (out/(item["clip"]+".lock")).open("a") as lock:
            try: fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError: continue
            if (out/(item["clip"]+".json")).exists(): continue
            run(item,model,out)
            count+=1
            if count==args.limit: break
