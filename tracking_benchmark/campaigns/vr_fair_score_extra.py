"""Score locally trained models on the VR-Folding cohort and compare them, asset for asset, with
Danny's team runs and the six published systems.

Per-clip metrics come from vr_fair_report.score_arrays (official TAP-Vid AJ / delta avg / OA, plus the
large-motion and reappearance diagnostics) and are averaged here by `summarize`, the one place the
table convention is defined: each condition (uniform, textured) is an equal-category mean over assets
(vr_fair_report.stratified; clips with no eligible samples are skipped), and a "mean" column is the
average of the two conditions. This reproduces the team table exactly from Danny's saved predictions
(vr_fair_team_runs.py checks it). Comparison rows are read from committed per-asset files:
  * published systems: docs/experiments/2026-10-28-vr-fair100/per_asset_official_metrics.csv
  * team runs:         docs/experiments/2026-12-17-vr-fair100-ditalltracker/team_runs_per_clip.csv
and restricted to the assets each local model completed, so partial runs still compare like for like.
Only runs whose clip hashes equal the reference inputs (input_hashes.csv) count.

    python -m tracking_benchmark.campaigns.vr_fair_score_extra --root results/vr_fair100_rebuild
"""
import argparse
import csv
import json
import math
from pathlib import Path
import time

import numpy as np

from tracking_benchmark.campaigns.vr_fair_report import CATEGORIES, LABELS, MODELS, collect, stratified
from tracking_benchmark.campaigns.vr_fair_worker import ROOT, write
from tracking_benchmark.core.extra_models import EVAL_SETTINGS, load_extra_models

PUBLISHED = ROOT / 'docs/experiments/2026-10-28-vr-fair100/per_asset_official_metrics.csv'
DOCS = ROOT / 'docs/experiments/2026-12-17-vr-fair100-ditalltracker'
TEAM_RUNS = DOCS / 'team_runs.json'
TEAM_PER_CLIP = DOCS / 'team_runs_per_clip.csv'
INPUT_HASHES = DOCS / 'input_hashes.csv'
PRIMARY = ['average_jaccard', 'delta_avg', 'occlusion_accuracy']
HARD = ['moving_pck4', 'reappearance_pck4', 'reappearance_correct_visible4']  # None: no eligible samples
METRICS = PRIMARY + HARD
CONDITIONS = ['uniform', 'texture']
TEAM_COLUMNS = [('Mean AJ', 'average_jaccard'), ('Large motion PCK@4', 'moving_pck4'),
                ('Reappearance PCK@4', 'reappearance_pck4'),
                ('Reappearance correct + visible@4', 'reappearance_correct_visible4')]


def number(x):
    """CSV/JSON value -> float, or None for a metric with no eligible samples."""
    if x is None or x == '':
        return None
    x = float(x)
    return None if math.isnan(x) else x


def category(group):
    return group.split('_')[1]


def summarize(per_asset, groups):
    """per_asset: (group, condition) -> {metric: value or None}. Returns, for every metric,
    `<condition>_<metric>` (stratified dict: mean, ci95, ...) and `mean_<metric>` (float: the average
    of the uniform and textured means, the team-table convention), plus a bootstrap interval for mean AJ."""
    result = {}
    for k in METRICS:
        for c in CONDITIONS:
            result[f'{c}_{k}'] = stratified([(category(g), per_asset[g, c][k]) for g in groups])
        means = [result[f'{c}_{k}'] for c in CONDITIONS]
        result[f'mean_{k}'] = None if None in means else float(np.mean([m['mean'] for m in means]))
    # AJ is defined on every clip, so this per-asset form has the same point estimate as mean_average_jaccard.
    result['mean_average_jaccard_ci'] = stratified(
        [(category(g), np.mean([per_asset[g, c]['average_jaccard'] for c in CONDITIONS])) for g in groups])
    return result


def paired_aj_difference(own, theirs, groups):
    return stratified([(category(g), np.mean([own[g, c]['average_jaccard'] - theirs[g, c]['average_jaccard']
                                              for c in CONDITIONS])) for g in groups])


def published_rows():
    """(group, condition, model) -> metrics of the six published systems."""
    out = {}
    with PUBLISHED.open() as f:
        for r in csv.DictReader(f):
            out[r['group'], r['condition'], r['model']] = {k: number(r[k]) for k in METRICS}
    return out


def team_runs():
    """(run id -> manifest entry, (group, condition, run id) -> metrics); empty rows if not yet scored."""
    runs = {r['id']: r for r in json.loads(TEAM_RUNS.read_text())['runs']}
    rows = {}
    if TEAM_PER_CLIP.exists():
        with TEAM_PER_CLIP.open() as f:
            for r in csv.DictReader(f):
                rows[r['group'], r['condition'], r['run']] = {k: number(r[k]) for k in METRICS}
    return runs, rows


def reference_inputs():
    with INPUT_HASHES.open() as f:
        return {(r['group'], r['condition']): r for r in csv.DictReader(f)}


def pct(x, ci=False):
    if x is None:
        return 'N/A'
    if isinstance(x, dict):
        return f"{100 * x['mean']:.2f}" + (f" [{100 * x['ci95'][0]:+.2f}, {100 * x['ci95'][1]:+.2f}]" if ci else '')
    return f'{100 * x:.2f}'


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root', type=Path, default=ROOT / 'results/vr_fair100_rebuild')
    p.add_argument('--models', nargs='+', help='model ids; default: every non-published model with job results in --root')
    p.add_argument('--out', type=Path, help='default: <root>/extra_report')
    a = p.parse_args()
    root = a.root.resolve(); out = (a.out or root / 'extra_report').resolve()
    published = published_rows(); runs, team = team_runs(); reference = reference_inputs()
    extra = load_extra_models()

    rows, failures = collect(root)  # scores each completed held-out job once; cached in scores_official_v1/
    models = a.models or sorted({r['model'] for r in rows} - set(MODELS))
    mine, mismatched = {}, []
    for r in rows:
        if r['model'] not in models:
            continue
        ref = reference.get((r['group'], r['condition']))
        if ref is None or (ref['gt_sha256'], ref['query_sha256']) != (r['gt_sha256'], r['query_sha256']):
            mismatched.append(dict(model=r['model'], group=r['group'], condition=r['condition'])); continue
        mine[r['group'], r['condition'], r['model']] = {k: r['metrics'][k] for k in METRICS}

    # One block per checkpoint, holding its evaluation settings (512 px, 256 px) side by side.
    blocks = {}
    for model in models:
        base = extra.get(model, {}).get('base', model)
        blocks.setdefault(base, []).append(model)
    order = {s: i for i, s in enumerate(EVAL_SETTINGS)}
    report = dict(updated_unix=time.time(), root=str(root.relative_to(ROOT)), checkpoints={},
                  hash_mismatched_runs=mismatched,
                  failed_jobs=[dict(model=f['model'], clip=f['clip'], status=f['status']) for f in failures
                               if f['model'] in models],
                  scope='Every row of a block is computed on the same held-out assets: those all of the block\'s '
                        'settings completed in both appearances. Conditions are equal-category means; "mean" columns '
                        'average the uniform and textured means (team-table convention).')
    lines = ['# VR-Folding: DiTallTracker against the team runs and the published systems', '',
             'Percentages on the 96-asset held-out cohort (192 clips, uniform and textured). Each condition is an '
             'equal-category mean over assets; a mean column averages the two conditions, as in the team table. '
             'Large motion: points at least 16 px (at 256x256) from their start. Reappearance: the first five visible '
             'frames after at least three hidden ones. Brackets: 95% asset-bootstrap interval of the paired mean-AJ '
             'difference (this checkpoint\'s 512 px row minus the row; 256 px if only that one ran).', '']
    if not team:
        lines += ['**Team rows missing:** run `python -m tracking_benchmark.campaigns.vr_fair_team_runs` first.', '']
    for base, ids in blocks.items():
        ids = sorted(ids, key=lambda m: order.get(extra.get(m, {}).get('setting'), 99))
        groups = sorted(g for g in {k[0] for k in mine} if all((g, c, m) in mine for c in CONDITIONS for m in ids))
        if not groups:
            report['checkpoints'][base] = dict(models=ids, assets=0); continue
        counts = {c: sum(category(g) == c for g in groups) for c in CATEGORIES}
        own = {m: {(g, c): mine[g, c, m] for g in groups for c in CONDITIONS} for m in ids}
        anchor = own[ids[0]]
        entries = []  # (label, steps or setting, summary, paired difference)
        for m in ids:
            spec = extra.get(m, {})
            entries.append((f"**{spec.get('label', m)}**", spec.get('short', m), summarize(own[m], groups),
                            None if m == ids[0] else paired_aj_difference(anchor, own[m], groups)))
        for rid, run in runs.items():
            if all((g, c, rid) in team for g in groups for c in CONDITIONS):
                theirs = {(g, c): team[g, c, rid] for g in groups for c in CONDITIONS}
                entries.append((run['label'], f"{run['start_step']:,} → {run['end_step']:,}", summarize(theirs, groups),
                                paired_aj_difference(anchor, theirs, groups)))
        published_entries = []
        for b in MODELS:
            theirs = {(g, c): published[g, c, b] for g in groups for c in CONDITIONS}
            published_entries.append((LABELS[b], 'released checkpoint', summarize(theirs, groups),
                                      paired_aj_difference(anchor, theirs, groups)))
        entries += sorted(published_entries, key=lambda e: -e[2]['mean_average_jaccard'])
        report['checkpoints'][base] = dict(
            models=ids, assets=len(groups), assets_by_category=counts, groups=groups,
            rows=[dict(label=l, steps=s, summary=x, paired_mean_aj_difference=d) for l, s, x, d in entries])

        lines += [f'## {base}', '',
                  f'{len(groups)} held-out assets ({", ".join(f"{k} {v}" for k, v in counts.items())})'
                  + (' — the full cohort.' if len(groups) == 96 else
                     ' — a subset of the 96; every row below is recomputed on these assets only.'), '',
                  '| Model / training variant | Start → end step or setting | '
                  + ' | '.join(name for name, _ in TEAM_COLUMNS) + ' | Mean AJ difference [95% CI] |',
                  '|---|---|' + '---:|' * (len(TEAM_COLUMNS) + 1)]
        for label, steps, s, diff in entries:
            lines.append(f'| {label} | {steps} | ' + ' | '.join(pct(s[f'mean_{k}']) for _, k in TEAM_COLUMNS)
                         + f" | {'—' if diff is None else pct(diff, True)} |")
        lines += ['', '| Model / training variant | ' + ' | '.join(
            f'{c.replace("texture", "Textured").replace("uniform", "Uniform")} {n}'
            for c in CONDITIONS for n in ['AJ', 'delta avg', 'OA']) + ' |',
                  '|---|' + '---:|' * 6]
        for label, steps, s, diff in entries:
            lines.append(f'| {label} | ' + ' | '.join(pct(s[f'{c}_{k}']) for c in CONDITIONS for k in PRIMARY) + ' |')
        lines.append('')
    if mismatched:
        lines += [f'{len(mismatched)} run(s) excluded: clip hashes differ from the reference inputs.', '']
    if report['failed_jobs']:
        lines += [f"{len(report['failed_jobs'])} failed job(s) for these models; see report.json.", '']
    out.mkdir(parents=True, exist_ok=True)
    write(out / 'report.json', report)
    (out / 'RESULTS.md').write_text('\n'.join(lines))
    with (out / 'per_asset.csv').open('w') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['model', 'group', 'category', 'condition', *METRICS])
        for (g, c, m), v in sorted(mine.items()):
            w.writerow([m, g, category(g), c, *['' if v[k] is None else v[k] for k in METRICS]])
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
