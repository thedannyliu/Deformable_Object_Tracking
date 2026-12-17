"""Compare finished DiTracker runs with paired AllTracker scores on all 96 assets."""
from pathlib import Path
from collections import Counter
import csv
import hashlib
import json
import subprocess
import sys

import numpy as np

ROOT=Path(__file__).resolve().parents[1]
AUDIT=ROOT.parent/"mu_zero_tracking_audit"
FROZEN=AUDIT/"results/vr_fair100_20261028"
OUT=Path("/storage/ice-shared/cs8803dml/Deformable-Tracking/results/vr_ditracker_open")
METRICS={"AJ":"average_jaccard","delta_avg":"average_pts_within_thresh","OA":"occlusion_accuracy"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    sys.path.insert(0,str(AUDIT/"scripts"))
    from vr_official_metrics import score
    rows=[]
    for frozen in sorted((FROZEN/"queue/alltracker").glob("*.json")):
        item=json.loads(frozen.read_text())
        if item["split"]!="evaluation":continue
        row=json.loads((OUT/(item["clip"]+".json")).read_text())
        baseline=json.loads((FROZEN/"scores_official_v1/alltracker"/frozen.name).read_text())
        for key in item:
            assert row[key]==item[key]
        assert baseline["group"]==item["source_group"] and baseline["condition"]==item["condition"]
        for key in ("gt_sha256","query_sha256"):
            assert row[key]==baseline[key]
        pred=OUT/(item["clip"]+".npz")
        clip=AUDIT/item["path"]
        with np.load(pred,allow_pickle=False) as arrays, np.load(clip/"gt.npz") as gt:
            expected=json.loads((clip/"queries.json").read_text())
            assert arrays["point_ids"].tolist()==[q["point_id"] for q in expected]
            np.testing.assert_allclose(arrays["queries"],[[q["frame_id"],q["x"],q["y"]] for q in expected],atol=1e-4,rtol=0)
            assert arrays["tracks"].shape==(item["frames"],len(expected),2)
            assert np.isfinite(arrays["tracks"]).all() and np.isfinite(arrays["visibility_score"]).all()
            assert np.array_equal(arrays["visible"],arrays["visibility_score"]>.6)
            replay=score(gt,arrays,arrays["queries"],(256,256))
            for key in METRICS.values():
                assert abs(replay[key]-row["metrics"][key])<1e-12
        record={k:row[k] for k in ("clip","source_group","category","condition","gpu","job","query_sha256","gt_sha256","rgb_sha256","initial_error_max")}
        record["prediction_sha256"]=sha(pred)
        for name,key in METRICS.items():
            record["DiTracker_"+name]=row["metrics"][key]
            record["AllTracker_"+name]=baseline["metrics"]["delta_avg" if name=="delta_avg" else key]
        rows.append(record)
    assert len(rows)==192 and len({r["source_group"] for r in rows})==96
    assert set(Counter((r["source_group"],r["condition"]) for r in rows).values())=={1}
    strata=Counter((r["category"],r["condition"]) for r in rows)
    assert len(strata)==8 and set(strata.values())=={24}
    with (OUT/"paired_scores.csv").open("w") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    summary={}
    for condition in ("uniform","texture"):
        subset=sorted([r for r in rows if r["condition"]==condition],key=lambda r:(r["category"],r["source_group"]))
        rng=np.random.default_rng(0)
        idx=(np.arange(4)[None,:,None]*24+rng.integers(24,size=(2000,4,24))).reshape(2000,96)
        summary[condition]={}
        for name in METRICS:
            dit=np.array([r["DiTracker_"+name] for r in subset])*100
            alltracker=np.array([r["AllTracker_"+name] for r in subset])*100
            delta=dit-alltracker
            summary[condition][name]=dict(DiTracker=dit.mean(),AllTracker=alltracker.mean(),
                difference_pp=delta.mean(),paired_ci95_pp=np.quantile(delta[idx].mean(1),[.025,.975]).tolist())
    hashes={p.name:sha(p) for p in (ROOT/"external/DiTracker/checkpoint").glob("*") if p.is_file()}
    result=dict(assets=96,clips=192,categories_per_condition={c:24 for c in ("Tshirt","Trousers","Top","Skirt")},
                bootstrap_replicates=2000,bootstrap_seed=0,summary_percent=summary,
                upstream_commit=subprocess.check_output(["git","-C",ROOT/"external/DiTracker","rev-parse","HEAD"],text=True).strip(),
                backbone_revision="1137dacfc2c9c012bed6a0793f4ecf2ca8e7ba01",checkpoint_sha256=hashes,
                script_sha256=sha(ROOT/"scripts/vr_ditracker.py"),paired_scores_sha256=sha(OUT/"paired_scores.csv"),
                model_settings=dict(resolution=[480,720],iterations=6,support_grid=5,seed_per_clip=0,
                                    precision="official CUDA bfloat16 autocast",visibility_threshold=.6),
                gpu_clip_counts=dict(Counter(r["gpu"] for r in rows)),initial_max_error_px=max(r["initial_error_max"] for r in rows))
    publication=AUDIT/"docs/experiments/2026-10-28-vr-fair100/results.json"
    published=json.loads(publication.read_text())
    assert set(published["cohort"])=={r["source_group"] for r in rows}
    table={}
    for system in published["summary"]:
        table[system["model"]]={cond:{name:100*system["conditions"][cond][
            "delta_avg" if name=="delta_avg" else key]["mean"] for name,key in METRICS.items()}
            for cond in ("uniform","texture")}
    for cond in ("uniform","texture"):
        for name in METRICS:
            assert np.isclose(table["alltracker"][cond][name],summary[cond][name]["AllTracker"])
    table["DiTracker (open, offline)"]={cond:{name:summary[cond][name]["DiTracker"] for name in METRICS}
                                          for cond in ("uniform","texture")}
    result["all_systems_percent"]=table
    result["historical_results_sha256"]=sha(publication)
    (OUT/"comparison.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    main()
