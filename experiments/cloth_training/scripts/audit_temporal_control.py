"""Compare a development-calibrated causal three-frame mean with fixed visibility hysteresis."""
from cloth_paths import CLOTH_REPOSITORY
import csv
import hashlib
import json
import os
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from vr_visibility_hysteresis import AUDIT, CALIBRATION, FINAL, OUT, ROOT, score, visibility
from tracking_benchmark.evaluation.vr_official_metrics import SOURCE as TAPVID_SOURCE

DEST = OUT.parent / "temporal_control"
TRIAL = ROOT / "results/wan_vr_occlusion_trial"
QUEUE = AUDIT / "results/vr_fair100_20261028/queue/alltracker"
METHODS = ("trailing_mean", "static", "hysteresis")
SCRIPT = Path(__file__).resolve()


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_json(path):
    return json.loads(path.read_text())


def csv_rows(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def load_clip(item, folder, checkpoint, adapter, checked_sources):
    source = AUDIT / item["path"]
    if item["clip"] not in checked_sources:
        for key, name in (("gt", "gt.npz"), ("rgb", "rgb.npy"), ("query", "queries.json"),
                          ("metadata", "metadata.json")):
            assert digest(source / name) == item[key + "_sha256"]
        checked_sources.add(item["clip"])
    points = read_json(source / "queries.json")
    query = np.array([[p["frame_id"], p["x"], p["y"]] for p in points], np.float32)
    assert (query[:, 0] == 0).all()
    path = folder / (item["clip"] + ".npz")
    with np.load(path) as pred, np.load(source / "gt.npz") as ref:
        gt = {k: ref[k] for k in ("visible", "position_labeled", "visibility_labeled", "tracks", "point_ids")}
        np.testing.assert_array_equal(query, pred["queries"])
        np.testing.assert_array_equal([p["point_id"] for p in points], pred["point_ids"])
        np.testing.assert_array_equal(pred["point_ids"], gt["point_ids"])
        assert str(pred["checkpoint_sha256"]) == checkpoint and str(pred["adapter_sha256"]) == adapter
        for key in ("query_sha256", "rgb_sha256"):
            assert str(pred[key]) == item[key]
        tracks = pred["tracks"]
        probabilities = pred["visibility_score"]
        np.testing.assert_array_equal(probabilities, pred["visibility_and_confidence"].prod(-1))
        assert probabilities.shape == (item["frames"], 16) and tracks.shape == (*probabilities.shape, 2)
        assert np.isfinite(tracks).all() and np.all((probabilities >= 0) & (probabilities <= 1))
    return gt, tracks, query, probabilities, digest(path)


def trailing_mean(probabilities):
    # Use available history for the first two frames. Accumulate in double precision.
    sums = probabilities.astype(np.float64)
    sums[1:] += probabilities[:-1]
    sums[2:] += probabilities[:-2]
    return sums / np.minimum(np.arange(len(sums)) + 1, 3)[:, None]


def average_jaccard(gt, tracks, query, mask):
    return 100 * score(gt, {"tracks": tracks, "visible": mask}, query, (256, 256))["average_jaccard"]


def reappearance(gt):
    known = gt["visibility_labeled"].astype(bool)
    truth = gt["visible"].astype(bool)
    visible = known & truth
    onset = visible[1:] & known[:-1] & ~truth[:-1]
    recent = np.zeros_like(visible)
    for offset in (1, 2, 3):
        if offset > 1:
            onset = onset[:-1] & visible[offset:]
        recent[offset:] |= onset
    return recent


def bootstrap_indices(categories):
    rng = np.random.default_rng(0)
    indices = []
    for category in sorted(set(categories)):
        group = np.flatnonzero(categories == category)
        indices.append(rng.choice(group, size=(2000, len(group)), replace=True))
    return np.concatenate(indices, axis=1)


def interval(value, replicates):
    return {"change_pp": float(value), "ci95_pp": np.quantile(replicates, [.025, .975]).tolist()}


def summarize(rows):
    groups = defaultdict(list)
    for row in rows:
        groups[row["category"], row["source_group"]].append(row)
    ordered = [groups[key] for key in sorted(groups)]
    categories = np.array([group[0]["category"] for group in ordered])
    assert len(ordered) == 96 and set(Counter(categories).values()) == {24}

    def reduce_garments(key, reduction):
        return np.array([reduction([row[key] for row in group]) for group in ordered])

    index = bootstrap_indices(categories)
    denom = reduce_garments("eligible", sum)
    has_events = denom > 0
    event_index = bootstrap_indices(categories[has_events])
    n_by_method = {m: reduce_garments(m + "_success", sum) for m in METHODS}
    rates = {m: 100 * n[has_events] / denom[has_events] for m, n in n_by_method.items()}
    aj = {m: reduce_garments(m + "_AJ", np.mean) for m in METHODS}
    out = dict(garments=len(groups), eligible_garments=int(has_events.sum()), eligible_samples=int(denom.sum()),
               reappearance_samples=int(reduce_garments("recent", sum).sum()), methods={}, hysteresis_minus={})
    for m in METHODS:
        n = n_by_method[m].sum()
        out["methods"][m] = dict(AJ_percent=float(aj[m].mean()), successes=int(n),
                                 localized_report_garment_percent=float(rates[m].mean()),
                                 localized_report_pooled_percent=float(100 * n / denom.sum()))
    for m in ("trailing_mean", "static"):
        da = aj["hysteresis"] - aj[m]
        dr = rates["hysteresis"] - rates[m]
        dn = n_by_method["hysteresis"] - n_by_method[m]
        out["hysteresis_minus"][m] = dict(
            AJ=interval(da.mean(), da[index].mean(1)),
            localized_report_garment=interval(dr.mean(), dr[event_index].mean(1)),
            localized_report_pooled=interval(100 * dn.sum() / denom.sum(),
                                             100 * dn[index].sum(1) / denom[index].sum(1)))
    return out


def main():
    DEST.mkdir(parents=True, exist_ok=True)
    old_selection = read_json(OUT / "development_selection.json")
    assert (old_selection["low"], old_selection["high"], old_selection["static_cutoff"]) == (.6, .95, .85)
    jobs = [read_json(path) for path in sorted(QUEUE.glob("*.json"))]
    dev = [item for item in jobs if item["split"] == "development"]
    test = [item for item in jobs if item["split"] == "evaluation"]
    assert sorted(item["clip"] for item in dev) == sorted(old_selection["development_clips"])
    assert len(dev) == 8 and len(test) == 192
    groups = [{item["source_group"] for item in subset} for subset in (dev, test)]
    assert len(groups[0]) == 4 and len(groups[1]) == 96 and groups[0].isdisjoint(groups[1])
    train_manifest = ROOT / "data/VR_Folding_train/manifest/train.json"
    train = {c.split("_", 1)[1] for c in read_json(train_manifest)["clips"]}
    assert train.isdisjoint(groups[0] | groups[1])
    for group in groups[0] | groups[1]:
        members = [item for item in jobs if item["source_group"] == group]
        assert sorted(i["condition"] for i in members) == ["texture", "uniform"]
        assert len({i["category"] for i in members}) == 1

    provenance = read_json(FINAL / "comparison.json")
    adapter = digest(SCRIPT.with_name("vr_wan_alltracker.py"))
    checkpoints = {25600: digest(FINAL.parent / "vr/step_25600.pt"),
                   26096: digest(TRIAL / "weighted/step_26096.pt")}
    assert provenance["adapter_sha256"] == adapter and provenance["checkpoints"]["vr"] == checkpoints[25600]
    checked = set()
    dev_hashes = {}
    grid_scores = defaultdict(list)
    for item in dev:
        gt, tracks, query, prob, dev_hashes[item["clip"]] = load_clip(
            item, CALIBRATION / "vr", checkpoints[25600], adapter, checked)
        smoothed = trailing_mean(prob)
        for i in range(1, 20):
            grid_scores[i].append(average_jaccard(gt, tracks, query, smoothed >= i / 20))
    means = {i: float(np.mean(values)) for i, values in grid_scores.items()}
    # Integer-grid distance gives an exact tiebreak around 0.60.
    cutoff = max(means, key=lambda i: (means[i], -abs(i - 12), -i)) / 20
    print("Frozen trailing-mean cutoff", cutoff, flush=True)

    evt_path = OUT / "event_counts.csv"
    events = {(r["clip"], int(r["step"])): r for r in csv_rows(evt_path) if r["event"] == "reappearance_missed"}
    aj_paths = {25600: OUT / "paired.csv", 26096: OUT / "transfer_26096.csv"}
    reference_aj = {step: {r["clip"]: float(r["AJ"]) for r in csv_rows(path)} for step, path in aj_paths.items()}
    saved = FINAL / "paired_scores.csv"
    assert digest(saved) == provenance["score_csv_sha256"]
    pred_hashes = {r["clip"]: r["vr_sha256"] for r in csv_rows(saved)}
    rows = []
    for step, folder in ((25600, FINAL / "vr"), (26096, TRIAL / "score_26096/weighted")):
        for item in test:
            gt, tracks, query, prob, pred_hash = load_clip(item, folder, checkpoints[step], adapter, checked)
            if step == 25600:
                assert pred_hash == pred_hashes[item["clip"]]
            masks = dict(trailing_mean=trailing_mean(prob) >= cutoff,
                         static=prob >= .85, hysteresis=visibility(prob, .6, .95))
            recent = reappearance(gt)
            eligible = recent & gt["position_labeled"].astype(bool)
            target = gt["tracks"][eligible].astype(float)
            assert np.isfinite(target).all()
            close = ((tracks[eligible].astype(float) - target) ** 2).sum(-1) < 16
            ref = events[item["clip"], step]
            assert recent.sum() == int(ref["denominator"])
            for method, key in (("hysteresis", "temporal"), ("static", "static")):
                assert np.count_nonzero(~masks[method][recent]) == int(ref[key])
            row = {k: item[k] for k in ("clip", "source_group", "condition", "category", "gt_sha256", "query_sha256", "rgb_sha256")}
            row.update(step=step, pred_sha256=pred_hash, recent=int(recent.sum()), eligible=int(eligible.sum()),
                       within_4px=int(close.sum()))
            for m in METHODS:
                row[m + "_AJ"] = average_jaccard(gt, tracks, query, masks[m])
                row[m + "_success"] = int((masks[m][eligible] & close).sum())
            assert abs(row["hysteresis_AJ"] - reference_aj[step][item["clip"]]) < 1e-7
            row["hyst_minus_mean_AJ_pp"] = row["hysteresis_AJ"] - row["trailing_mean_AJ"]
            row["hyst_minus_mean_localized_pp"] = (
                100 * (row["hysteresis_success"] - row["trailing_mean_success"]) / row["eligible"]
                if row["eligible"] else "")
            rows.append(row)
        print("Scored", step, flush=True)

    paired = DEST / "paired.csv"
    with paired.with_suffix(".tmp").open("w") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    paired.with_suffix(".tmp").replace(paired)
    sources = [SCRIPT, SCRIPT.with_name("vr_visibility_hysteresis.py"), SCRIPT.with_name("score_visibility_reappearance.py"),
               SCRIPT.with_name("vr_wan_alltracker.py"), CLOTH_REPOSITORY / "tracking_benchmark/evaluation/vr_official_metrics.py", TAPVID_SOURCE,
               OUT / "development_selection.json", evt_path, *aj_paths.values(), saved, FINAL / "comparison.json", train_manifest]
    summary = dict(
        job=os.environ.get("SLURM_JOB_ID"), numpy=np.__version__,
        source_sha256={str(p): digest(p) for p in sources}, checkpoints_sha256=checkpoints, paired_sha256=digest(paired),
        dev_prediction_sha256=dev_hashes, development_AJ_percent={f"{i / 20:.2f}": means[i] for i in means},
        selected_cutoff=cutoff,
        methods="Trailing three-frame mean of visibility times confidence, available frames at startup. Cutoff maximizes mean 25600 development clip AJ, ties closest to .60 then lower. Hysteresis .60/.95, static .85. All scores on identical tracks within each checkpoint.",
        event="First three consecutive known-visible samples after known-hidden. Require labeled position for the sample. Count visible reports with Euclidean error strictly below four pixels at 256x256.",
        aggregation="Equal garment weights for AJ (average both appearances within garment for combined). For localized reporting, garment-specific successes divided by eligible samples, aggregating appearances within garment first for combined. Separate sample-pooled fraction provided. Exclude garments with zero eligible samples from equal-garment localized mean.",
        interval="Paired percentile interval, 2000 garment bootstrap replicates within garment category, seed 0, fixed development-selected cutoffs. Both appearances share each garment draw in the combined result.",
        results={})
    for step in checkpoints:
        summary["results"][step] = {
            c: summarize([r for r in rows if r["step"] == step and c in ("both", r["condition"])])
            for c in ("both", "uniform", "texture")}
    out = DEST / "summary.json"
    out.with_suffix(".tmp").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n")
    out.with_suffix(".tmp").replace(out)


if __name__ == "__main__":
    main()
