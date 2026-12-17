"""Paired training-target by inference-rule contrasts and prospective sample-size scenarios."""
from collections import defaultdict
import csv
import json
import math
from pathlib import Path
from statistics import NormalDist

import numpy as np


def keyed(path):
    with path.open() as handle:
        rows = list(csv.DictReader(handle))
    mapping = {(r['category'], r['source_group'], r['condition']):r for r in rows}
    assert len(mapping) == len(rows)
    return mapping


def interaction(hard_path, five_path, per_category):
    hard = keyed(hard_path)
    five = keyed(five_path)
    n = 4*per_category
    assert hard.keys() == five.keys() and len(hard) == 2*n
    by_garment = defaultdict(list)
    for key in sorted(hard):
        h, f = hard[key], five[key]
        assert h['clip'] == f['clip']
        ht, ft = float(h['AJ']), float(f['AJ'])
        hs, fs = ht-float(h['diff_AJ']), ft-float(f['diff_AJ'])
        by_garment[key[:2]].append([hs,fs,ht,ft,fs-hs,ft-ht,(ft-ht)-(fs-hs)])
    assert len(by_garment)==n and all(len(pair)==2 for pair in by_garment.values())
    cats = [cat for cat, _ in sorted(by_garment)]
    assert len(set(cats)) == 4 and all(cats.count(c)==per_category for c in cats)
    matrix = np.array([np.mean(by_garment[key],axis=0) for key in sorted(by_garment)])
    names = ['hard_static','five_static','hard_temporal','five_temporal',
             'five_minus_hard_static','five_minus_hard_temporal','interaction']
    indices = (per_category*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(per_category,size=(2000,4,per_category))).reshape(2000,n)
    means = matrix.mean(0)
    intervals = np.quantile(matrix[indices].mean(1), [.025,.975],axis=0)
    return {name:{'mean':means[i], 'ci95':intervals[:,i].tolist()} for i,name in enumerate(names)}


def summarize(evidence):
    results = interaction(evidence/'temporal_hard.csv', evidence/'temporal_five.csv',24)
    reserve = {}
    if (evidence/'reserve_confidence_five.csv').exists():
        reserve = interaction(evidence/'reserve_confidence_hard.csv', evidence/'reserve_confidence_five.csv',6)
    # Plan an independent balanced garment cohort. Use external-to-the-future pilot variances.
    pilot = keyed(evidence/'reserve_secondary.csv')
    pairs = defaultdict(list)
    for (cat, garment, condition), row in pilot.items():
        pairs[cat,garment].append(float(row['after'])-float(row['before']))
    assert len(pairs)==24 and all(len(r)==2 for r in pairs.values())
    categories = defaultdict(list)
    for (cat, garment), diff in pairs.items():
        categories[cat].append(np.mean(diff))
    assert len(categories)==4 and all(len(r)==6 for r in categories.values())
    sd = np.sqrt(np.mean([np.var(values,ddof=1) for values in categories.values()]))
    z = NormalDist().inv_cdf(.975) + NormalDist().inv_cdf(.8)
    plans=[{'target_pp':effect,'sd_multiplier':factor,
            'total_garments':4*math.ceil((z*sd*factor/effect)**2/4)}
           for effect in [.25,.50,.75] for factor in [1.,1.25]]
    return dict(fixed_checkpoint_steps=26592,garments=96,contrasts=results,reserve_contrasts=reserve,
                prospective=dict(pilot_within_category_sd=sd,alpha=.05,power=.8,plans=plans))


if __name__=='__main__':
    print(json.dumps(summarize(Path(__file__).resolve().parent/'evidence'),indent=2))
