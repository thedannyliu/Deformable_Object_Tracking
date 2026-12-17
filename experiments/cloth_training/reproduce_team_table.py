"""Rebuild the eight VR-Folding rows in the team report (standard library only)."""
import csv
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from math import isfinite

MODELS = [
    ("Native AllTracker", "Kubric", "25,600", "Native AllTracker / Kubric 25600"),
    ("Native AllTracker", "VR", "25,600", "Native AllTracker / VR 25600"),
    ("WAN + AllTracker", "Kubric", "25,600", "WAN + AllTracker / Kubric 25600"),
    ("WAN + AllTracker", "VR", "25,600", "WAN + AllTracker / VR 25600"),
    ("Released DiTracker", "Zero-shot", "0", "Released DiTracker / zero-shot"),
    ("CogVideoX + CoTracker3", "Released / VR", "3,968", "Released DiTracker / VR 3968"),
    ("CogVideoX + CoTracker3", "Fresh / VR", "3,968", "Fresh CogVideoX + CoTracker3 / VR 3968"),
    ("CogVideoX + AllTracker", "Fresh / VR", "3,968", "Fresh CogVideoX + AllTracker / VR 3968"),
]
METRICS = ["average_jaccard", "moving_pck4", "reappearance_pck4", "reappearance_correct_visible4"]

def main():
    root = Path(__file__).resolve().parent
    values = defaultdict(list)
    seen = set()
    cohorts = defaultdict(dict)
    categories = {"Tshirt", "Trousers", "Top", "Skirt"}
    with (root / "evidence" / "cloth-event-per-asset.csv").open() as f:
        for r in csv.DictReader(f):
            key = (r["model"], r["condition"], r["asset"])
            if key in seen:
                raise ValueError(f"Duplicate garment result: {key}")
            seen.add(key)
            if r["condition"] not in {"uniform", "texture"} or r["category"] not in categories:
                raise ValueError(f"Unrecognized evaluation group: {key}")
            cohorts[r["model"], r["condition"]][r["asset"]] = r["category"]
            for metric in METRICS:
                if r[metric]:
                    value = float(r[metric])
                    if not isfinite(value) or not 0 <= value <= 1:
                        raise ValueError(f"Invalid {metric} for {key}")
                    values[r["model"], metric, r["condition"], r["category"]].append(value)
    reference = cohorts[MODELS[0][3], "uniform"]
    if any(list(reference.values()).count(cat) != 24 for cat in categories):
        raise ValueError("Expected 24 test garments in each category")
    for _, _, _, model in MODELS:
        for condition in ("uniform", "texture"):
            if cohorts[model, condition] != reference:
                raise ValueError(f"Different test garments or categories: {model}, {condition}")
    out = csv.writer(sys.stdout)
    out.writerow(["Tracker", "Training", "Steps", *METRICS])
    for display, setting, steps, key in MODELS:
        result = []
        for m in METRICS:
            means = []
            for condition in ("uniform", "texture"):
                cats = [v for (k, metric, cond, _), v in values.items()
                        if (k, metric, cond) == (key, m, condition)]
                expected = 93 if m.startswith("reappearance") else 96
                if len(cats) != 4 or sum(map(len, cats)) != expected:
                    raise ValueError(f"Incomplete coverage: {key}, {m}, {condition}")
                means.append(mean(mean(v) for v in cats))
            result.append(f"{100 * mean(means):.2f}")
        out.writerow([display, setting, steps, *result])

if __name__ == "__main__":
    main()
