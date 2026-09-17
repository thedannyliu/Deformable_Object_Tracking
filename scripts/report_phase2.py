"""Compact phase-two tables and descriptive paired source-group differences."""
import csv
import json
from pathlib import Path
import re
import numpy as np
ROOT=Path(__file__).resolve().parents[1];DOC=ROOT/'docs/experiments/2026-09-16-phase2';BASE=ROOT/'results/3d_audit_phase2'


def fmt(value):
    return 'NA' if value is None else f'{value:.4f}'


def write_csv(path,rows):
    if not rows:return
    with path.open('w') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)


def main():
    records=[];depth_rows=[];native_records=[]
    for path in sorted((BASE/'depth').glob('*/*/metrics.json')):
        d=json.loads(path.read_text());records.append(d)
        variants={k:v for k,v in d['strata']['all_visible'].items() if k in ['bilinear','nearest','boundary_aware','estimated']}
        variants['original_bilinear_self_init']=d['original_bilinear']
        practical=path.parent/'metrics_native_init.json'
        if practical.exists():
            native=json.loads(practical.read_text());native_records.append(native)
            for k,v in native['results'].items():variants[k+'_native_init']=v
        native_lifting=path.parent/'native_lifting.json'
        if native_lifting.exists():variants.update(json.loads(native_lifting.read_text())['results'])
        for name,v in variants.items():depth_rows.append(dict(sequence=d['sequence'],method=name,delta_avg=v['delta_avg'],epe_mean=v['epe3d_dataset_units']['mean'],epe_median=v['epe3d_dataset_units']['median'],finite_fraction=v['finite_3d']))
    (DOC/'depth_results.json').write_text(json.dumps(records,indent=2));write_csv(DOC/'depth_per_clip.csv',depth_rows)
    (DOC/'depth_native_results.json').write_text(json.dumps(native_records,indent=2))
    summary=[]
    for name in sorted({r['method'] for r in depth_rows}):
        rows=[r for r in depth_rows if r['method']==name]
        summary.append(dict(method=name,clips=len(rows),**{k:float(np.mean([r[k] for r in rows])) for k in ['delta_avg','epe_mean','epe_median','finite_fraction']}))
    (DOC/'depth_summary.json').write_text(json.dumps(summary,indent=2))
    pairs=[]
    for left,right in [('bilinear','original_bilinear_self_init'),('nearest','bilinear'),('boundary_aware','bilinear'),('nearest_native_init','original_bilinear_self_init'),('boundary_aware_native_init','original_bilinear_self_init'),('nearest','estimated'),('boundary_aware_native_init','alltracker_native_nearest_lift')]:
        groups={}
        for sequence in sorted({r['sequence'] for r in depth_rows}):
            methods={r['method']:r for r in depth_rows if r['sequence']==sequence}
            if left not in methods or right not in methods:continue
            group=re.split(r'_(?:3rd|ego)',Path(sequence).parent.name)[0]
            groups.setdefault(group,[]).append(methods[left]['delta_avg']-methods[right]['delta_avg'])
        if not groups:continue
        v=np.array([np.mean(a) for a in groups.values()]);rng=np.random.default_rng(20260916)
        ci=np.quantile(rng.choice(v,(10000,len(v)),replace=True).mean(1),[.025,.975])
        pairs.append(dict(left=left,right=right,source_groups=len(groups),clips=sum(map(len,groups.values())),delta_difference=float(v.mean()),descriptive_bootstrap95=ci.tolist()))
    (DOC/'depth_paired.json').write_text(json.dumps(pairs,indent=2))
    dot=json.loads((DOC/'dot_results.json').read_text()) if (DOC/'dot_results.json').exists() else []
    dot_rows=[]
    for r in dot:
        for subset in ['visible','all_nodes','corners','interior','common_visible','first_update','shared_finite_visible']:
            v=r['results'][subset]
            if v is None:continue
            dot_rows.append(dict(scene=r['scene'],stride=r['stride'],method=r['method'],subset=subset,epe=v['epe_mean'],normalized_epe=v['normalized_epe_mean'],finite_fraction=v['finite_fraction'],relative_pck02=v['relative_pck']['0.02'],reference_edge_rmse=r['edge_error_to_material_reference_rmse']))
    write_csv(DOC/'dot_summary.csv',dot_rows)
    lines=['# Phase-two inference results','',
      'No training. P0 and P1–P3 are development diagnostics; P0b and P2b are explicitly adaptive follow-ups. Original batch results are preserved.','',
      '## P0: depth and initialization','',
      'Bilinear / nearest / boundary-aware / estimated use identical first-frame GT 3D queries. Original baseline uses its resized input depth for initialization. The *_native_init controls initialize from native first-frame INPUT depth only; they do not use GT trajectory depth. Estimated geometry retains its original first-frame scale calibration.','',
      '| Condition | Clips | 2D delta avg | Mean 3D EPE | Mean per-clip 3D median | Finite |','|---|---:|---:|---:|---:|---:|']
    for d in summary:lines.append(f"| {d['method']} | {d['clips']} | {d['delta_avg']:.4f} | {d['epe_mean']:.4f} | {d['epe_median']:.4f} | {d['finite_fraction']:.1%} |")
    lines+=['','3D values use dataset units. Depth treatment also changes the existing automatic depth ROI, recorded in each run. The GT initialization conditions diagnose geometry sensitivity; they are not deployable initialization. The native-input conditions are practical within a supplied-depth benchmark, not proof of a deployable monocular system.','',
      '| Paired comparison (left minus right) | Source groups | 2D delta difference | Descriptive 95% interval |','|---|---:|---:|---|']
    for d in pairs:
        lo,hi=d['descriptive_bootstrap95'];lines.append(f"| {d['left']} − {d['right']} | {d['source_groups']} | {d['delta_difference']:.4f} | [{lo:.4f}, {hi:.4f}] |")
    lines+=['','Groups merge related camera suffixes and adjacent clips. Intervals are exploratory, not multiplicity-corrected confirmatory tests. Boundary-stratified raw metrics are in `depth_results.json`.','',
      '## P1 and P2: material identity at stride 1','',
      'Only C01 and C05 passed the strict release-coordinate gate. Depth/masks are derived from reference meshes. GT material binding is fixed at initialization, never rematched later. Raw EPE is in unverified PLY units; normalized EPE divides by the initial graph bounding-box diagonal. Cross-scene raw values are not pooled.','',
      '| Scene | Method | Visible material EPE | Finite visible | Relative PCK 2% | Shared-finite EPE | Corner EPE (all) | Reference edge RMSE |','|---|---|---:|---:|---:|---:|---:|---:|']
    for r in dot:
        if r['stride']!=1:continue
        v=r['results']['visible'];c=r['results']['corners']
        shared=r['results']['shared_finite_visible']
        lines.append(f"| {r['scene']} | {r['method']} | {fmt(v['epe_mean'])} | {v['finite_fraction']:.1%} | {v['relative_pck']['0.02']:.3f} | {fmt(shared['epe_mean']) if shared else 'NA'} | {fmt(c['epe_mean'])} | {fmt(r['edge_error_to_material_reference_rmse'])} |")
    lines+=['','GT-2D lifting is evaluator-only. Missing predictions remain failures in relative PCK and are accompanied by coverage; EPE is conditional on finite outputs. Even GT-2D lifting loses depth at rasterized mask boundaries under strict bilinear sampling, so coverage loss is not purely RGB-tracker failure. Shared-finite EPE is an added diagnostic restricted to points where all four primary methods produce finite 3D positions; it must not replace the full-set PCK/coverage results. Graph methods additionally use masks/topology. TAPIP3D depth is normalized by the first-frame median, then predictions are converted back for scoring.','',
      'The predeclared P2 intervention removes corner replacement only. P2b additionally disables tracking contour erosion in a 2×2 control; all variants preserve the exact official initialization. P2b is post hoc after a negative C01 P2 result. Reference edge RMSE compares predicted edge lengths to actual material-reference edge lengths at each frame, not to an assumed rigid initial graph.','',
      '## P3: matched-timestamp material error','',
      'Each condition is scored on the same 19 post-initialization source indices (multiples of six). Labels are frame strides, not physical FPS.','',
      '| Scene | Stride | Method | Visible material EPE | Finite visible | Relative PCK at 2% |','|---|---:|---|---:|---:|---:|']
    for r in dot:
        if r['method'] in ['gt2d_lifted','no_contour_erosion','no_contour_erosion_no_corner_replacement']:continue
        v=r['results']['common_visible'];lines.append(f"| {r['scene']} | {r['stride']} | {r['method']} | {fmt(v['epe_mean'])} | {v['finite_fraction']:.1%} | {v['relative_pck']['0.02']:.3f} |")
    lines+=['','## Review and limits','',
      '- Two calibrated scenes and short 120-frame excerpts do not constitute a broad deformable benchmark. Other release scenes failed the unmodified coordinate gate.','- No forecasting or training-supervision causal claim is tested. No novelty claim is made for these baseline interventions.','- Raw predictions/GT overlays and figures: `results/3d_audit_phase2/`.','- Protocol and adaptation history: `PROTOCOL.md`, `EXECUTION_LOG.md`.','']
    (DOC/'RESULTS.md').write_text('\n'.join(lines))
    print('Report:',len(records),'P0 clips;',len(dot),'DOT method/stride settings',flush=True)


if __name__=='__main__':main()
