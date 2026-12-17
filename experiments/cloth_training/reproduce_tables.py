"""Recompute the report's paired AJ contrasts offline using the bundled per-clip records."""
from check_confidence_interaction import summarize as confidence_interaction
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parent/'evidence'


def summarize(path, label, a=None, b=None, scale=1):
    with (ROOT/path).open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==192 and len({r['clip'] for r in rows})==192
    for condition in ('uniform','texture'):
        group=sorted((r for r in rows if r['condition']==condition),key=lambda r:(r['category'],r['source_group']))
        assert len({r['source_group'] for r in group})==96
        assert len({r['category'] for r in group})==4 and all(group[i]['category']==group[i+23]['category'] for i in range(0,96,24))
        d=np.array([(float(r[a])-float(r[b]))*scale if b else float(r[a]) for r in group])
        indices=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        low,high=np.quantile(d[indices].mean(axis=1),[.025,.975])
        print(f'{label:38} {condition:8} {d.mean():+6.2f}  [{low:+.2f}, {high:+.2f}]')


def paired_garments(rows, expected):
    groups = defaultdict(list)
    for row in rows:
        groups[row['category'], row['source_group']].append(row)
    assert len(groups) == expected
    for pair in groups.values():
        assert sorted(r['condition'] for r in pair) == ['texture','uniform']
    return [groups[key] for key in sorted(groups)]


def verify_controls():
    with (ROOT/'temporal_control.csv').open() as handle:
        rows = list(csv.DictReader(handle))
    archive = json.loads((ROOT/'temporal_control.json').read_text())
    for step in ('25600', '26096'):
        groups = paired_garments([r for r in rows if r['step'] == step], 96)
        aj = [np.mean([float(r['hysteresis_AJ']) - float(r['trailing_mean_AJ']) for r in pair]) for pair in groups]
        localized = []
        for pair in groups:
            count = sum(int(r['eligible']) for r in pair)
            if count:
                localized.append(100 * sum(int(r['hysteresis_success']) - int(r['trailing_mean_success']) for r in pair) / count)
        expected = archive['results'][step]['both']['hysteresis_minus']['trailing_mean']
        for metric, observed in [('AJ', aj), ('localized_report_garment', localized)]:
            np.testing.assert_allclose(np.mean(observed), expected[metric]['change_pp'], atol=1e-9)
            print(f'{step} hysteresis minus mean, {metric}: {np.mean(observed):+.2f} pp')

    digest = hashlib.sha256((ROOT/'reserve_plan.json').read_bytes()).hexdigest()
    for contrast in ('reserve_primary', 'reserve_secondary'):
        with (ROOT/(contrast+'.csv')).open() as handle:
            groups = paired_garments(list(csv.DictReader(handle)), 24)
        evidence = json.loads((ROOT/(contrast+'.json')).read_text())
        assert evidence['plan_sha256'] == digest
        assert len({p[0]['category'] for p in groups}) == 4
        assert all(len({p[0]['category'] for p in groups[i:i+6]}) == 1 for i in range(0,24,6))
        differences = np.array([np.mean([float(r['after']) - float(r['before']) for r in pair]) for pair in groups])
        indices = (6*np.arange(4)[None,:,None] + np.random.default_rng(0).integers(6,size=(2000,4,6))).reshape(2000,24)
        interval = np.quantile(differences[indices].mean(1), [.025, .975])
        expected = evidence['scores']['both']
        np.testing.assert_allclose([differences.mean(), *interval], [expected['difference'], *expected['paired_interval']], atol=1e-9)
        print(f'{contrast}_AJ_pp = {differences.mean():.6f}  [{interval[0]:+.2f}, {interval[1]:+.2f}]')


if __name__=='__main__':
    summarize('wan_25600.csv','WAN VR minus Kubric','vr_AJ','kubric_AJ',100)
    summarize('native_25600.csv','Native minus WAN','native_AJ','wan_AJ',100)
    summarize('native_kubric_25600.csv','Native minus WAN on Kubric','native_AJ','wan_AJ',100)
    summarize('domain_interaction_25600.csv','Domain gain, WAN minus native','interaction_AJ')
    if (ROOT/'dit_cutoff_paired.csv').exists():
        summarize('dit_cutoff_paired.csv','DiTracker fitted minus standard cutoff','after','before')
        with (ROOT/'dit_cutoff_paired.csv').open() as handle:
            groups=paired_garments(list(csv.DictReader(handle)),96)
        aj=np.mean([np.mean([float(r['after']) for r in pair]) for pair in groups])
        print(f'dit_496_cutoff_mean_AJ = {aj:.6f}')
    if (ROOT/'dit_fresh_cutoff_paired.csv').is_file():
        summarize('dit_fresh_cutoff_paired.csv','New head fitted minus standard cutoff','after','before')
        with (ROOT/'dit_fresh_cutoff_paired.csv').open() as handle:
            groups=paired_garments(list(csv.DictReader(handle)),96)
        aj=np.mean([np.mean([float(r['after']) for r in pair]) for pair in groups])
        print(f'dit_fresh_496_cutoff_mean_AJ = {aj:.6f}')
    for arm in ('dit_open','dit_fresh','cog_alltracker'):
        path=ROOT/f'{arm}_continued_scores.csv'
        if path.exists():
            with path.open() as handle:
                rows=list(csv.DictReader(handle))
            paired_garments(rows,96)
            result=json.loads((ROOT/f'{arm}_continued_result.json').read_text())
            for c in ('uniform','texture'):
                aj=np.mean([float(r['AJ']) for r in rows if r['condition']==c])
                np.testing.assert_allclose(aj,result['heldout'][c]['AJ'])
                print(f"{arm} selected step {result['step']}, {c} AJ = {aj:.6f}")
    for path in sorted(ROOT.glob('cog_confidence_seed_*.csv')):
        summarize(path.name,path.stem,'five','four')
        with path.open() as handle:
            groups=paired_garments(list(csv.DictReader(handle)),96)
        diff=np.mean([np.mean([float(r['five'])-float(r['four']) for r in pair]) for pair in groups])
        summary=json.loads((ROOT/'cog_confidence_summary.json').read_text())
        np.testing.assert_allclose(diff,summary[path.stem.split('_')[-1]]['change'])
    summarize('weighted_26096.csv','Occlusion weight 2 minus 1','weighted_AJ','control_AJ')
    summarize('temporal_25600.csv','Two cutoffs minus calibrated static','diff_AJ')
    summarize('temporal_26096.csv','Transferred cutoffs minus standard','diff_AJ')
    summarize('temporal_26096.csv','Transferred cutoffs minus static 0.85','vs_calibrated_AJ')
    verify_controls()
    study=confidence_interaction(ROOT)
    for n,group in [(96,'contrasts'),(24,'reserve_contrasts')]:
        if study[group]:
            print(f"confidence_interaction_{n} = {study[group]['interaction']['mean']:.6f}")
    for f in sorted(ROOT.glob('one_pass_*.csv')):
        name=f.stem.removeprefix('one_pass_')
        summarize(f.name,name,'after','before')
        with f.open() as handle:
            runs=list(csv.DictReader(handle))
        for condition in ('uniform','texture'):
            mean=np.mean([float(r['after']) for r in runs if r['condition']==condition])
            model={'cog_alltracker':'cog_alltracker','confidence_five_minus_four':'wan_five','public_finetuning':'dit_open','new_tracking_weights':'dit_fresh'}[name]
            print(f'{model}_{condition}_AJ = {mean:.6f}')
