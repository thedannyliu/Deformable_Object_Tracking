"""Score the LR-search trials on the held-out CoTracker3 Kubric videos and pick the best learning rate and schedule.

Every trial folder under <search_dir> (written by lr_search_trials.sh) is scored at its last step, along with the
checkpoint the trials started from, using eval_ditalltracker.py's evaluation (AJ, d_avg, OA). Trials that did not
reach their last step are reported but not picked. The table goes to <search_dir>/results.json, and the
highest-AJ trial's settings to --out, which train_kubric_frac.sh reads. Run from the repo root.
"""
import argparse
import json
from pathlib import Path

import torch

from datasets.cotracker_kubric_dataset import kubric_val_dataset
from ditalltracker.eval_ditalltracker import evaluate, load_model


def score(path, dataset):
    model = load_model(path)
    aj, d_avg, oa = evaluate(model, dataset, "clean", 0)
    del model
    torch.cuda.empty_cache()
    return {"aj": aj, "d_avg": d_avg, "oa": oa}


if __name__ == "__main__":
    torch.set_grad_enabled(False)
    parser = argparse.ArgumentParser()
    parser.add_argument("search_dir", type=Path, help="checkpoints/ditalltracker/lr_search/<init tag>")
    parser.add_argument("--out", required=True, help="JSON for the chosen lr and schedule")
    args = parser.parse_args()

    dataset = kubric_val_dataset()
    trials = sorted(d for d in args.search_dir.iterdir() if (d / "run.json").is_file())
    assert trials, f"no trials in {args.search_dir}"
    runs = [json.loads((d / "run.json").read_text()) for d in trials]
    init_ckpt = runs[0]["init_ckpt"]
    assert all(r["init_ckpt"] == init_ckpt for r in runs), "trials started from different checkpoints"

    rows = [{"trial": "init (no fine-tuning)", **score(init_ckpt, dataset)}]
    print(f"{rows[0]['trial']}: AJ {rows[0]['aj']:.1f}", flush=True)
    for d, run in zip(trials, runs):
        ckpts = sorted(d.glob("model-*.pth"))  # zero-padded step numbers
        step = int(ckpts[-1].stem.split("-")[-1]) if ckpts else 0
        row = {"trial": d.name, "lr": run["lr"], "schedule": run["schedule"], "steps": step,
               "max_steps": run["max_steps"], "complete": step == run["max_steps"]}
        if ckpts:
            row.update(score(ckpts[-1], dataset))
        rows.append(row)
        print(f"{d.name}: step {step}/{run['max_steps']}; AJ {row.get('aj', float('nan')):.1f}", flush=True)

    (args.search_dir / "results.json").write_text(json.dumps(rows, indent=1))
    print(f"\n{'trial':<24}{'steps':>12}{'AJ':>7}{'d_avg':>7}{'OA':>7}")
    for r in rows:
        steps = f"{r['steps']}/{r['max_steps']}" if "steps" in r else ""
        print(f"{r['trial']:<24}{steps:>12}" + "".join(f"{r.get(k, float('nan')):>7.1f}" for k in ("aj", "d_avg", "oa")))

    complete = [r for r in rows if r.get("complete")]
    assert complete, "no trial reached its last step"
    best = max(complete, key=lambda r: r["aj"])
    Path(args.out).write_text(json.dumps(
        {"lr": best["lr"], "schedule": best["schedule"], "init_ckpt": init_ckpt, "trial": best["trial"],
         "val_aj": best["aj"], "val_d_avg": best["d_avg"], "val_oa": best["oa"], "init_val_aj": rows[0]["aj"]},
        indent=1) + "\n")
    print(f"\nbest: {best['trial']} (AJ {best['aj']:.1f}; init {rows[0]['aj']:.1f}) -> {args.out}")
