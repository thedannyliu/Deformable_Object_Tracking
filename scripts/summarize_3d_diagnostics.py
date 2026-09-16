"""Descriptive paired pilot statistics; the source group, not each point, is sampled."""
import json
import re
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / 'docs/experiments/2026-09-16'


def main():
    rows = [json.loads(p.read_text()) for p in sorted((ROOT/'results/3d_audit/lsfodyssey').glob('*/*/metrics.json'))]
    pairs = [('tapip3d_reference', 'tapip3d_estimated'),
             ('alltracker_reference', 'tapip3d_reference'),
             ('alltracker_estimated', 'tapip3d_estimated')]
    records = []
    for subset in ['results', 'reference_consistent_results']:
        for left, right in pairs:
            for metric in ['delta_avg', 'epe3d_mean', 'epe3d_median']:
                groups = {}
                for row in rows:
                    def value(method):
                        result = row[subset][method]
                        return result['delta_avg'] if metric == 'delta_avg' else result['epe3d_dataset_units'][metric.split('_')[-1]]
                    if subset not in row: continue
                    group = re.split(r'_(?:3rd|ego)', Path(row['sequence']).parent.name)[0]
                    groups.setdefault(group, []).append(value(left) - value(right))
                if not groups: continue
                # Related views and adjacent clips receive one group-level weight.
                values = np.array([np.mean(v) for v in groups.values()])
                rng = np.random.default_rng(20260916)
                bootstrap = rng.choice(values, (10000, len(values)), replace=True).mean(1)
                records.append(dict(subset=subset, left=left, right=right, metric=metric,
                    source_groups=len(values), clips=sum(map(len, groups.values())),
                    group_weighted_difference=float(values.mean()),
                    exploratory_cluster_bootstrap_95pct=np.quantile(bootstrap, [.025, .975]).tolist(),
                    per_group={k:float(np.mean(v)) for k,v in groups.items()}))
    (DOC/'lsfodyssey_paired_diagnostics.json').write_text(json.dumps(dict(
        interpretation='Left minus right; higher delta_avg and lower EPE are better. Descriptive development pilot. Groups merge camera suffixes and adjacent clips; few groups limit uncertainty estimates. No multiplicity correction or confirmatory significance claim.', rows=records), indent=2))
    audit = json.loads((DOC/'reference_depth_audit.json').read_text())['rows']
    summary = {}
    for method in sorted({r['method'] for r in audit}):
        selected = [r for r in audit if r['method'] == method]
        summary[method] = dict(sequences=len(selected), **{key:float(np.mean([r[key] for r in selected])) for key in ['within_5pct','within_10pct','absolute_mean','absolute_median']})
    (DOC/'reference_depth_summary.json').write_text(json.dumps(dict(
        interpretation='Equal weight per video. GT UV and GT trajectory depth are used only by the evaluator; these are depth consistency diagnostics, not tracker scores.', results=summary),indent=2))


if __name__ == '__main__': main()
