"""Score locally trained models on the rebuilt VR-Folding cohort and compare them, asset for asset,
with the six published systems.

Metrics come from vr_fair_report (score_arrays: official TAP-Vid AJ / delta avg / OA plus the
custom diagnostics; stratified: equal-category means with an asset bootstrap), so they are defined in
one place and identical to the published tables. Published systems are read from the committed
per_asset_official_metrics.csv and restricted to the same held-out assets, so partial runs still
give a like-for-like comparison. Only clips whose gt/query SHA256 equal the published ones count.

    python -m tracking_benchmark.campaigns.vr_fair_score_extra --root results/vr_fair100_rebuild
"""
import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import time

import numpy as np

from tracking_benchmark.campaigns.vr_fair_report import CATEGORIES, LABELS, MODELS, collect, stratified
from tracking_benchmark.campaigns.vr_fair_worker import ROOT, write
from tracking_benchmark.core.extra_models import load_extra_models

PUBLISHED = ROOT / 'docs/experiments/2026-10-28-vr-fair100/per_asset_official_metrics.csv'
PRIMARY = ['average_jaccard', 'delta_avg', 'occlusion_accuracy']
CONDITIONS = ['uniform', 'texture']


def published_rows():
    """(group, condition, model) -> primary metrics and reference hashes of the published runs."""
    out = {}
    with PUBLISHED.open() as f:
        for r in csv.DictReader(f):
            out[r['group'], r['condition'], r['model']] = dict(
                category=r['category'], gt_sha256=r['gt_sha256'], query_sha256=r['query_sha256'],
                **{k: float(r[k]) for k in PRIMARY})
    return out


def summarize(per_asset, groups):
    """per_asset: (group, condition) -> metrics. Equal-category means over `groups`."""
    result = {}
    for c in CONDITIONS:
        for k in PRIMARY:
            result[f'{c}_{k}'] = stratified([(g.split('_')[1], per_asset[g, c][k]) for g in groups])
    result['mean_average_jaccard'] = stratified(
        [(g.split('_')[1], np.mean([per_asset[g, c]['average_jaccard'] for c in CONDITIONS])) for g in groups])
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--root', type=Path, default=ROOT / 'results/vr_fair100_rebuild')
    p.add_argument('--models', nargs='+', help='default: every non-published model with job results in --root')
    p.add_argument('--out', type=Path, help='default: <root>/extra_report')
    a = p.parse_args()
    root = a.root.resolve(); out = (a.out or root / 'extra_report').resolve()
    published = published_rows()

    rows, failures = collect(root)  # scores each completed held-out job once; cached in scores_official_v1/
    models = a.models or sorted({r['model'] for r in rows} - set(MODELS))
    labels = {**LABELS, **{k: v['label'] for k, v in load_extra_models().items()}}
    mine, mismatched = {}, []
    for r in rows:
        if r['model'] not in models:
            continue
        ref = published.get((r['group'], r['condition'], 'alltracker'))
        if ref is None or (ref['gt_sha256'], ref['query_sha256']) != (r['gt_sha256'], r['query_sha256']):
            mismatched.append(dict(model=r['model'], group=r['group'], condition=r['condition'])); continue
        mine[r['group'], r['condition'], r['model']] = dict(
            category=r['category'], **{k: r['metrics'][k] for k in PRIMARY})

    report = dict(updated_unix=time.time(), root=str(root.relative_to(ROOT)), models={},
                  hash_mismatched_runs=mismatched,
                  failed_jobs=[dict(model=f['model'], clip=f['clip'], status=f['status']) for f in failures
                               if f['model'] in models],
                  scope='Same held-out assets for every row of a model block; published rows from '
                        'per_asset_official_metrics.csv. Mean AJ = mean of uniform and textured AJ per asset.')
    lines = ['# VR-Folding: local models against the published systems', '',
             'Official TAP-Vid AJ, delta average and OA (percent) on the rebuilt cohort; every block uses '
             'only the held-out assets that model completed in both appearances, and the published rows '
             'are restricted to the same assets. Means weight the four categories equally; brackets are '
             '95% asset-bootstrap intervals.', '']
    for model in models:
        groups = sorted({g for (g, c, m) in mine if m == model and all((g, cc, model) in mine for cc in CONDITIONS)})
        if not groups:
            report['models'][model] = dict(assets=0); continue
        counts = {c: sum(g.split('_')[1] == c for g in groups) for c in CATEGORIES}
        own = {(g, c): mine[g, c, model] for g in groups for c in CONDITIONS}
        block = dict(assets=len(groups), assets_by_category=counts, groups=groups,
                     summary=summarize(own, groups), published={}, paired_mean_aj_difference={})
        for base in MODELS:
            theirs = {(g, c): published[g, c, base] for g in groups for c in CONDITIONS}
            block['published'][base] = summarize(theirs, groups)
            block['paired_mean_aj_difference'][base] = stratified(
                [(g.split('_')[1], np.mean([own[g, c]['average_jaccard'] - theirs[g, c]['average_jaccard']
                                            for c in CONDITIONS])) for g in groups])
        report['models'][model] = block

        def pct(x, ci=False):
            if x is None:
                return 'N/A'
            return f"{100 * x['mean']:.2f}" + (f" [{100 * x['ci95'][0]:+.2f}, {100 * x['ci95'][1]:+.2f}]" if ci else '')
        lines += [f'## {labels.get(model, model)}', '',
                  f'{len(groups)} held-out assets ({", ".join(f"{k} {v}" for k, v in counts.items())})'
                  + (' — the full published cohort.' if len(groups) == 96 else ' — a subset of the 96; '
                     'published rows below are recomputed on these assets only.'), '',
                  '| System | Uniform AJ | Uniform delta avg | Uniform OA | Textured AJ | Textured delta avg | Textured OA | Mean AJ | Mean AJ, this model minus row [95% CI] |',
                  '|---|---:|---:|---:|---:|---:|---:|---:|---:|']
        entries = [(f'**{labels.get(model, model)}**', block['summary'], None)]
        entries += [(LABELS[b], block['published'][b], block['paired_mean_aj_difference'][b]) for b in MODELS]
        for name, s, diff in sorted(entries, key=lambda e: -e[1]['mean_average_jaccard']['mean']):
            cells = [pct(s[f'{c}_{k}']) for c in CONDITIONS for k in PRIMARY] + [pct(s['mean_average_jaccard'])]
            lines.append(f'| {name} | ' + ' | '.join(cells) + f" | {'—' if diff is None else pct(diff, True)} |")
        lines.append('')
    if mismatched:
        lines += [f'{len(mismatched)} run(s) excluded: clip hashes differ from the published package.', '']
    if report['failed_jobs']:
        lines += [f"{len(report['failed_jobs'])} failed job(s) for these models; see report.json.", '']
    out.mkdir(parents=True, exist_ok=True)
    write(out / 'report.json', report)
    (out / 'RESULTS.md').write_text('\n'.join(lines))
    with (out / 'per_asset.csv').open('w') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['model', 'group', 'category', 'condition', *PRIMARY])
        for (g, c, m), v in sorted(mine.items()):
            w.writerow([m, g, v['category'], c, *[v[k] for k in PRIMARY]])
    print('\n'.join(lines))


if __name__ == '__main__':
    main()
