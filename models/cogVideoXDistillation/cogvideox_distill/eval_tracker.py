"""DAVIS (clean and corrupted) scores of DiTallTracker with a student in place of CogVideoX-2B.

The tracker head comes from a DiTallTracker run trained on the teacher's features and is used unchanged (decoupled
distillation, as in MobileSAM): if the student reproduces the teacher's Q/K, the head needs no retraining. The head
must come from a run whose LoRA matches the one the student was distilled from (quick_dit: the released LoRA).
Reuses eval_ditalltracker.py's evaluation, so scores are comparable with it. Run from the repo root:

    python models/cogVideoXDistillation/cogvideox_distill/eval_tracker.py --head checkpoints/ditalltracker/quick_dit \
        teacher checkpoints/cogvideox_distill/<exp>/student-0020000.pt
"""
import argparse
from pathlib import Path

import torch

from cogvideox_distill.common import GIB, cap_memory
from cogvideox_distill.extractors import FeatureAllTracker, load_extractor
from datasets.davisdataset import DavisDataset
from ditalltracker.corruptions import CORRUPTIONS
from ditalltracker.eval_ditalltracker import evaluate

if __name__ == "__main__":
    torch.set_grad_enabled(False)
    parser = argparse.ArgumentParser()
    parser.add_argument("extractors", nargs="+", help="teacher, teacher:<lora>, or student checkpoint files")
    parser.add_argument("--head", required=True, help="DiTallTracker checkpoint file or run folder (latest step)")
    parser.add_argument("--conditions", nargs="+", default=["clean", *CORRUPTIONS])
    parser.add_argument("--severity", type=int, default=2)
    args = parser.parse_args()

    cap_memory()
    head = Path(args.head)
    head = max(head.glob("model-*.pth")) if head.is_dir() else head
    state = torch.load(head, map_location="cpu")["model"]
    dataset = DavisDataset("data/tapvid_davis", crop_size=(384, 512))
    for spec in args.extractors:
        model = FeatureAllTracker(load_extractor(spec))
        model.load_head(state)
        model.cuda().eval()
        torch.cuda.reset_peak_memory_stats()
        for condition in args.conditions:
            aj, d_avg, oa = evaluate(model, dataset, condition, args.severity)
            print(f"{spec} with head {head} {condition}: AJ {aj:.1f}  d_avg {d_avg:.1f}  OA {oa:.1f}  "
                  f"(peak allocated {torch.cuda.max_memory_allocated() / GIB:.1f} GiB)", flush=True)
        del model
        torch.cuda.empty_cache()
