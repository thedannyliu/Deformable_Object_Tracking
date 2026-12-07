"""Collect the DAVIS evaluation results printed in models/DiTallTracker/logs/*.out into CSV and Markdown.

It reads the lines eval_ditalltracker.py prints:
    checkpoint checkpoints/ditalltracker/quick_dit/model-000002000.pth
    checkpoints/ditalltracker/quick_dit clean: AJ 63.3  d_avg 76.6  OA 89.6
Metric names are taken from the log lines, so they stay defined only in the evaluation code.
If the same checkpoint file was scored in several jobs, the summary keeps the latest job; eval_all.csv keeps every row.

Usage, from the repo root:
    python models/DiTallTracker/analysis/collect_eval.py
Writes models/DiTallTracker/analysis/results/{eval_all.csv, eval_summary.csv, eval_summary.md}.
"""
import argparse
import csv
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULT = re.compile(r"^(?P<path>\S+) (?P<cond>[\w-]+): (?P<metrics>(?:[\w-]+ -?\d+(?:\.\d+)?\s*)+)$")
METRIC = re.compile(r"([\w-]+) (-?\d+(?:\.\d+)?)")
STEP = re.compile(r"model-0*(\d+)\.pth$")


def run_name(path):
    """checkpoints/ditalltracker/quick_dit -> quick_dit; checkpoints/alltracker.pth -> alltracker"""
    p = Path(path)
    if p.suffix == ".pth" and p.name.startswith("model-"):
        p = p.parent
    return p.stem if p.suffix == ".pth" else p.name


def parse_log(log):
    job = re.search(r"_(\d+)\.out$", log.name)
    rows, checkpoint, date = [], None, ""
    for line in log.read_text(errors="replace").splitlines():
        line = line.strip()
        if line.startswith("Begin Slurm Prolog:"):
            date = line.split(":", 1)[1].strip()
        elif line.startswith("checkpoint "):
            checkpoint = line.split(" ", 1)[1]
        elif m := RESULT.match(line):
            # eval_ditalltracker.py prints "checkpoint <file>" before scoring each model; use it when it matches
            ckpt = checkpoint if checkpoint and checkpoint.startswith(m["path"]) else m["path"]
            step = STEP.search(ckpt)
            for name, value in METRIC.findall(m["metrics"]):
                rows.append({
                    "run": run_name(m["path"]), "step": step.group(1) if step else "", "checkpoint": ckpt,
                    "condition": m["cond"], "metric": name, "value": float(value),
                    "job": job.group(1) if job else "", "job_start": date, "log": log.name})
    return rows


def label(row):
    return f"{row['run']} @ {row['step']}" if row["step"] else row["run"]


def write_csv(path, rows, fields):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--logs", type=Path, default=HERE.parent / "logs")
    parser.add_argument("--out", type=Path, default=HERE / "results")
    parser.add_argument("--baseline", default="alltracker", help="run that differences are measured against")
    args = parser.parse_args()

    logs = sorted(args.logs.glob("*.out"))
    rows = [r for log in logs for r in parse_log(log)]
    if not rows:
        raise SystemExit(f"no evaluation results found in {args.logs}")
    args.out.mkdir(parents=True, exist_ok=True)
    write_csv(args.out / "eval_all.csv", rows, list(rows[0]))

    # Summary: latest job per (checkpoint file, condition, metric)
    latest = {}
    for r in sorted(rows, key=lambda r: int(r["job"] or 0)):
        latest[(r["checkpoint"], r["condition"], r["metric"])] = r
    keep = list(latest.values())
    first_seen = lambda items: list(dict.fromkeys(items))
    models = first_seen(label(r) for r in sorted(keep, key=lambda r: (int(r["job"] or 0), r["run"])))
    conditions = first_seen(r["condition"] for r in keep)
    metrics = first_seen(r["metric"] for r in keep)
    corrupted = [c for c in conditions if c != "clean"]
    value = {(label(r), r["condition"], r["metric"]): r["value"] for r in keep}
    info = {label(r): r for r in keep}

    def get(model, cond, metric):
        if cond == "corrupted mean":
            vals = [value.get((model, c, metric)) for c in corrupted]
            return sum(vals) / len(vals) if vals and None not in vals else None
        return value.get((model, cond, metric))

    columns = conditions + (["corrupted mean"] if corrupted else [])
    summary = []
    for model in models:
        row = {"model": model, "checkpoint": info[model]["checkpoint"], "job": info[model]["job"]}
        for metric in metrics:
            for cond in columns:
                v = get(model, cond, metric)
                row[f"{metric}/{cond}"] = "" if v is None else round(v, 2)
        summary.append(row)
    write_csv(args.out / "eval_summary.csv", summary, list(summary[0]))

    base = next((m for m in models if info[m]["run"] == args.baseline), None)
    md = ["# DiTallTracker evaluation results", "",
          f"Collected from {len(logs)} logs in `{args.logs.relative_to(HERE.parent.parent.parent)}` "
          f"by `analysis/collect_eval.py`. All numbers are percentages; higher is better. "
          "**Bold** marks the best score in each column.", ""]
    if base:
        md += [f"Values in brackets are the difference from `{base}`.", ""]
    for metric in metrics:
        md += [f"## {metric}", "", "| model | " + " | ".join(columns) + " |",
               "|---|" + "---:|" * len(columns)]
        best = {c: max((get(m, c, metric) for m in models if get(m, c, metric) is not None), default=None)
                for c in columns}
        for model in models:
            cells = []
            for cond in columns:
                v = get(model, cond, metric)
                if v is None:
                    cells.append("–")
                    continue
                cell = f"{v:.1f}"
                if base and model != base and get(base, cond, metric) is not None:
                    cell += f" ({v - get(base, cond, metric):+.1f})"
                cells.append(f"**{cell}**" if v == best[cond] else cell)
            md.append(f"| {model} | " + " | ".join(cells) + " |")
        md.append("")
    md += ["## Sources", "", "| model | checkpoint | job | job start | log |", "|---|---|---|---|---|"]
    for model in models:
        r = info[model]
        md.append(f"| {model} | `{r['checkpoint']}` | {r['job']} | {r['job_start']} | `{r['log']}` |")
    (args.out / "eval_summary.md").write_text("\n".join(md) + "\n")
    print(f"{len(rows)} results from {len(logs)} logs -> {args.out}/eval_all.csv, eval_summary.csv, eval_summary.md")


if __name__ == "__main__":
    main()
