"""Score the first-frame VR-Folding predictions saved by vr_wan_alltracker.py."""
from cloth_paths import CLOTH_REPOSITORY
from collections import Counter
import csv
import json
from pathlib import Path
import sys

import numpy as np

from summarize_vr_ditracker import AUDIT, FROZEN, METRICS, OUT as OPEN, sha

from tracking_benchmark.evaluation.vr_official_metrics import provenance, score

OUT = OPEN.parent / "vr_wan_alltracker_epoch_16f"
TRAIN = OPEN.parent / "wan_alltracker_epoch_16f"
MODES = ("frozen", "lora")


def collect():
    prior = json.loads((OPEN / "comparison.json").read_text())
    assert sha(OPEN / "paired_scores.csv") == prior["paired_scores_sha256"]
    with (OPEN / "paired_scores.csv").open() as f:
        reference = {r["clip"]: r for r in csv.DictReader(f)}
    checks = json.loads((TRAIN / "comparison.json").read_text())["modes"]
    for mode in MODES:
        assert checks[mode]["checkpoint_sha256"] == sha(TRAIN / mode / "latest.pt")
    adapter = sha(Path(__file__).with_name("vr_wan_alltracker.py"))
    rows = []
    for path in sorted((FROZEN / "queue/alltracker").glob("*.json")):
        item = json.loads(path.read_text())
        if item["split"] != "evaluation":
            continue
        clip = item["clip"]
        ref = reference[clip]
        folder = AUDIT / item["path"]
        for key, filename in (("gt","gt.npz"), ("query","queries.json"), ("rgb","rgb.npy")):
            assert sha(folder / filename) == item[key + "_sha256"] == ref[key + "_sha256"]
        row = {k: item[k] for k in ("clip", "source_group", "condition", "category", "frames", "gt_sha256", "query_sha256", "rgb_sha256")}
        points = json.loads((folder / "queries.json").read_text())
        queries = np.array([[p["frame_id"],p["x"],p["y"]] for p in points], dtype=np.float32)
        ids = [p["point_id"] for p in points]
        for base in ("DiTracker", "AllTracker"):
            for metric in METRICS:
                row[base + "_" + metric] = float(ref[base + "_" + metric])
        with np.load(folder / "gt.npz") as gt:
            assert gt["point_ids"].tolist() == ids
            stationary = dict(tracks=np.broadcast_to(queries[:,1:],gt["tracks"].shape), visible=np.ones_like(gt["visible"]))
            stationary_scores = score(gt, stationary, queries, (256, 256))
            for metric, key in METRICS.items():
                row["stationary_" + metric] = stationary_scores[key]
            known = gt["visibility_labeled"][1:].astype(bool)
            row["gt_visible_fraction"] = float(gt["visible"][1:][known].mean())
            for mode in MODES:
                file = OUT / mode / (clip + ".npz")
                with np.load(file,allow_pickle=False) as pred:
                    assert pred["tracks"].shape == (item["frames"],16,2)
                    assert pred["point_ids"].tolist() == ids
                    np.testing.assert_array_equal(pred["queries"], queries)
                    for key in ("query_sha256", "rgb_sha256"):
                        assert str(pred[key]) == item[key]
                    assert str(pred["checkpoint_sha256"]) == checks[mode]["checkpoint_sha256"]
                    assert str(pred["adapter_sha256"]) == adapter
                    assert np.isfinite(pred["tracks"]).all() and np.isfinite(pred["visibility_score"]).all()
                    assert np.array_equal(pred["visible"], pred["visibility_and_confidence"].prod(-1) >= .6)
                    results = score(gt, pred, queries, (256,256))
                    for metric, key in METRICS.items():
                        row[mode + "_" + metric] = results[key]
                    row[mode + "_visible_fraction"] = float(pred["visible"][1:][known].mean())
                    row[mode + "_initial_max_error_px"] = float(np.linalg.norm(pred["tracks"][0]-queries[:,1:],axis=-1).max())
                    row[mode + "_gpu"] = str(pred["gpu"])
                    row[mode + "_job"] = str(pred["job"])
                    row[mode + "_prediction_sha256"] = sha(file)
        rows.append(row)
    assert set(reference) == {r["clip"] for r in rows} and len(rows) == 192
    groups = Counter((r["source_group"],r["condition"]) for r in rows)
    assert len(groups) == 192 and all(n == 1 for n in groups.values())
    assert {r["source_group"] for r in rows if r["condition"]=="uniform"} == {r["source_group"] for r in rows if r["condition"]=="texture"}
    return rows, {m:checks[m]["checkpoint_sha256"] for m in MODES}, adapter


def aggregate(rows):
    report = {}
    pairs = (("lora","frozen"),("lora","AllTracker"),("frozen","AllTracker"),("lora","DiTracker"),("frozen","DiTracker"),
             ("lora","stationary"),("frozen","stationary"))
    for condition in ("uniform","texture"):
        group = sorted((r for r in rows if r["condition"]==condition), key=lambda r:(r["category"],r["source_group"]))
        assert len(group)==96 and set(Counter(r["category"] for r in group).values()) == {24}
        indices = (24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        def percent(key):
            return 100*np.array([r[key] for r in group],float)
        table = {m: {k: float(percent(m+"_"+k).mean()) for k in METRICS} for m in (*MODES,"AllTracker","DiTracker","stationary")}
        ci = {}
        for lhs,rhs in pairs:
            metrics = {}
            for k in METRICS:
                diff = percent(lhs+"_"+k)-percent(rhs+"_"+k)
                metrics[k] = {"difference_pp":float(diff.mean()),"ci95_pp":np.quantile(diff[indices].mean(1),[.025,.975]).tolist()}
            ci[lhs+" minus "+rhs]=metrics
        report[condition] = dict(scores_percent=table, paired=ci,
                                 labeled_visible_percent={m:float(percent(m+"_visible_fraction").mean()) for m in (*MODES,"gt")})
    return report


if __name__ == "__main__":
    rows, checkpoints, adapter = collect()
    summary = aggregate(rows)
    csv_path = OUT / "paired_scores.csv"
    with csv_path.with_suffix(".tmp").open("w") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    csv_path.with_suffix(".tmp").replace(csv_path)
    result = dict(assets=96, clips=192, predictions=len(rows)*2, checkpoints=checkpoints,
                  adapter_sha256=adapter, score_csv_sha256=sha(csv_path), scorer=provenance(),
                  head="AllTracker 16-frame windows, stride 8, three updates, FP32, 256x256",
                  query_anchor="WAN Q at frame zero from first 16 frames, fixed for full clip",
                  wan_new_keys="frame zero + seven preceding frames + eight new frames; retain new keys",
                  visibility="bilinearly sampled visibility times confidence >= 0.6",
                  paired_bootstrap="2000 repeats resampling assets within four garment categories; seed 0",
                  hardware={m:dict(Counter(r[m+"_gpu"] for r in rows)) for m in MODES},
                  jobs={m:dict(Counter(r[m+"_job"] for r in rows)) for m in MODES},
                  max_query_frame_error_px={m:max(r[m+"_initial_max_error_px"] for r in rows) for m in MODES},
                  summary=summary)
    target = OUT / "comparison.json"
    target.with_suffix(".tmp").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    target.with_suffix(".tmp").replace(target)
    print(json.dumps(summary,indent=2))
