"""Build English results, plots and interactive reference/prediction trajectory views."""
import csv
import html
import json
from pathlib import Path
import subprocess
import numpy as np
ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/experiments/2026-09-16'
OUT=ROOT/'results/3d_audit'


def main():
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    OUT.mkdir(parents=True,exist_ok=True);DOC.mkdir(parents=True,exist_ok=True)
    audits=[]
    for p in sorted((OUT/'trackdeform').glob('*/*/audit.json')):
        d=json.loads(p.read_text());d['artifact_directory']=str(p.parent.relative_to(ROOT));audits.append(d)
    compact=[{**{k:d[k] for k in ['object','mode','input_fps','repeat','host','frames','core_fps','init_seconds','update_p50_ms','update_p95_ms','driver_seconds','artifact_directory']},**d['metrics']} for d in audits]
    (DOC/'trackdeform_results.json').write_text(json.dumps(compact,indent=2))
    if compact:
        with (DOC/'trackdeform_results.csv').open('w') as f:
            w=csv.DictWriter(f,fieldnames=list(compact[0]));w.writeheader();w.writerows(compact)
    # Evaluate frequency variants at their common ORIGINAL frame IDs.
    common_rows=[]
    for kind in ['fabric','cloth']:
        group=[d for d in audits if d['object']==kind and d['mode']=='official' and d['repeat']==0]
        if len(group)<4:continue
        common=sorted(set.intersection(*(set(d['source_frame_ids'][1:]) for d in group)))
        for d in group:
            rows=json.loads((ROOT/d['artifact_directory']/'frame_metrics.json').read_text())
            selected=[r for r in rows if d['source_frame_ids'][r['frame']] in common]
            valid=[r for r in selected if r['success'] and np.isfinite(r['edge_rmse_mm']) and np.isfinite(r['cd'])]
            common_rows.append(dict(object=kind,input_fps=d['input_fps'],common_timestamps=len(common),success_fraction=len(valid)/len(common),
                                    edge_rmse_mm=float(np.mean([r['edge_rmse_mm'] for r in valid])) if valid else None,
                                    chamfer_mm=float(np.mean([r['cd'] for r in valid])) if valid else None))
    (DOC/'trackdeform_frequency_common_frames.json').write_text(json.dumps(common_rows,indent=2))
    if common_rows:
        fig,axes=plt.subplots(1,2,figsize=(10,4))
        for kind in ['fabric','cloth']:
            rows=sorted([r for r in common_rows if r['object']==kind],key=lambda r:r['input_fps'])
            if not rows:continue
            for ax,key in zip(axes,['edge_rmse_mm','chamfer_mm']):ax.plot([r['input_fps'] for r in rows],[r[key] for r in rows],'-o',label=kind)
        for ax,title in zip(axes,['Edge-length RMSE (mm)','Input-cloud Chamfer (mm)']):ax.set(xlabel='Input FPS',ylabel=title);ax.legend();ax.grid(alpha=.25)
        fig.suptitle('TrackDeform3D: shape agreement at common timestamps (not material accuracy)');fig.tight_layout();fig.savefig(OUT/'frequency_shape.png',dpi=160);plt.close(fig)
    lsfo=[]
    for p in sorted((OUT/'lsfodyssey').glob('*/*/metrics.json')):lsfo.append(json.loads(p.read_text()))
    (DOC/'lsfodyssey_results.json').write_text(json.dumps(lsfo,indent=2))
    summary={}
    for method in ['tapip3d_estimated','tapip3d_reference','alltracker_estimated','alltracker_reference','gt2d_estimated','gt2d_reference']:
        rows=[r['results'][method] for r in lsfo]
        if rows:summary[method]=dict(sequences=len(rows),delta_avg=float(np.mean([r['delta_avg'] for r in rows])),
          epe3d=float(np.mean([r['epe3d_dataset_units']['mean'] for r in rows if r['epe3d_dataset_units'] is not None])),
          epe3d_video_median=float(np.mean([r['epe3d_dataset_units']['median'] for r in rows if r['epe3d_dataset_units'] is not None])),finite_3d=float(np.mean([r['finite_3d'] for r in rows])))
    (DOC/'lsfodyssey_summary.json').write_text(json.dumps(summary,indent=2))
    lines=['# Inference-only 3D tracking audit','',
      'Status is based on completed artifacts, not submitted jobs. No tracker or world model was trained.','',
      'The clearest current signals are: T-shirt shape consistency deteriorates at low input FPS; reference-depth resampling materially compromises the LSFOdyssey geometry intervention; and DOT corner material error appears at the first update. These support targeted geometry/identity diagnostics, not a claim that one method solves deformable tracking.','',
      '## Existing six clips','',
      'Completed 12 frozen-track lifting runs (six clips × AllTracker/CoTracker3). All annotated visible positions have usable cached depth; maximum round-trip error is 0.0000208 source pixels. This validates conversion, not 3D accuracy. The original 2D scores are unchanged. Cached VGGT geometry has unverified metric scale.','',
      'See `six_clip_lifting.csv` and `six_clip_lifting.json` for per-clip results and input hashes.','',
      '## Official TrackDeform3D samples','',
      'The first 300 source frames are used. Input FPS labels use the official driver\'s nominal 30 FPS and strides 1/2/3/6; the downloaded RGB-D arrays contain no capture timestamps. Raw predictions are scored. Upstream videos show offline Gaussian-smoothed tracks. Supplied depth/masks and optional EE association are privileged relative to RGB-only input. Core timing excludes loading, mask production, rendering and evaluation.','',
      '| Object | Mode | Input FPS | Repeat | Core FPS | p95 update ms | Valid metric frames | Edge RMSE mm | Chamfer mm |',
      '|---|---|---:|---:|---:|---:|---:|---:|---:|']
    for d in compact:
        lines.append(f"| {d['object']} | {d['mode']} | {d['input_fps']:g} | {d['repeat']} | {d['core_fps']:.2f} | {d['update_p95_ms']:.1f} | {d['successful_metric_frames']}/{d['total_postinit_frames']} | {d['edge_rmse_mm_mean'] if d['edge_rmse_mm_mean'] is not None else 'NA'} | {d['chamfer_mm_mean'] if d['chamfer_mm_mean'] is not None else 'NA'} |")
    lines += ['', '**These are shape-consistency metrics against the input geometry, not independent material-point tracking accuracy.** Repeat runs on each object use the same requested CPU host; cross-object speed differences include point count/topology and host differences.','',
      'Frequency comparisons must use the common-timestamp table; full-run means above sample different timestamps at different FPS.','',
      'Upstream Chamfer evaluation samples clouds/surfaces; different frame strides can change random samples. Small Chamfer differences should not be interpreted as deterministic accuracy gains.','']
    lines += ['EE audit: T-shirt official and no-EE raw trajectories are exactly identical in this sample. The released `ClothTrackerFull._track` fixes four re-detected geometric corners directly rather than consulting the initialized EE mapping. Consequently, this is not evidence that an active EE constraint has no benefit. Fabric trajectories do change when EE input is removed.','']
    if common_rows:
        lines += ['Matched timestamps (49 post-initialization source frames per run):','',
          '| Object | Input FPS | Edge RMSE mm | Chamfer mm |','|---|---:|---:|---:|']
        for d in sorted(common_rows,key=lambda r:(r['object'],-r['input_fps'])):
            lines.append(f"| {d['object']} | {d['input_fps']:g} | {d['edge_rmse_mm']:.3f} | {d['chamfer_mm']:.3f} |")
        lines += ['']
    lines += [
      '## LSFOdyssey depth intervention','',f'Completed sequences: {len(lsfo)}/20. All groups use reference cameras; estimated depth receives one first-frame-only reference scale. Scores are descriptive development-pilot results. 3D errors use dataset units.','',
      '| Method | Videos | 2D delta avg | Mean 3D EPE | Mean of per-video 3D medians | Finite 3D fraction |','|---|---:|---:|---:|---:|---:|']
    for name,d in summary.items():lines.append(f"| {name} | {d['sequences']} | {d['delta_avg']:.4f} | {d['epe3d']:.5f} | {d['epe3d_video_median']:.5f} | {d['finite_3d']:.4f} |")
    lines += ['', 'Reference-depth quality: supplied depth and trajectory depth disagree at some visible GT points. Bilinear resizing can mix foreground and distant background. Full results remain primary; per-sequence JSON also reports a 5% native-and-working depth consistency stratum. That stratum was introduced after inspecting the first pilot and is exploratory. It must not be presented as a pre-registered clean-test score.']
    depth_summary=DOC/'reference_depth_summary.json'
    if depth_summary.exists():
        lines += ['', '| Depth sampling diagnostic | Videos | Within 5% of trajectory depth |','|---|---:|---:|']
        for method,d in json.loads(depth_summary.read_text())['results'].items():
            lines.append(f"| {method} | {d['sequences']} | {d['within_5pct']:.1%} |")
        lines += ['', 'Equal weight per video. This establishes that resampling contributes substantially to the reference condition; current results do not isolate correspondence under perfect geometry. Native nearest sampling also has disagreement, so resolution alone is not a complete explanation.']
    paired=DOC/'lsfodyssey_paired_diagnostics.json'
    if paired.exists():
        lines += ['', 'Paired source-group diagnostics (left minus right; positive 2D delta is better):','',
          '| Subset | Comparison | Source groups | 2D delta difference | Exploratory bootstrap 95% interval |','|---|---|---:|---:|---|']
        for d in json.loads(paired.read_text())['rows']:
            if d['metric']!='delta_avg':continue
            lo,hi=d['exploratory_cluster_bootstrap_95pct']
            lines.append(f"| {d['subset']} | {d['left']} − {d['right']} | {d['source_groups']} | {d['group_weighted_difference']:.4f} | [{lo:.4f}, {hi:.4f}] |")
        lines += ['', 'Adjacent clips and camera variants are grouped by source name before resampling. Few source groups, development-set selection and post hoc stratification limit inference; these intervals are not confirmatory significance tests. Raw paired 3D statistics are in `lsfodyssey_paired_diagnostics.json`.']
    sample_results=[]
    for p in sorted((OUT/'sample_baselines').glob('*/*/shape_comparison.json')):
        sample_results.append(json.loads(p.read_text()))
    lines += ['', '## Sensor-sample neural baselines','',f'Completed object/frame-rate settings: {len(sample_results)}/8. All methods share the finite first-frame official graph nodes (fabric 36; T-shirt 57). TAPIP3D receives their initial 3D positions; RGB trackers receive their projections. Future depth holes remain invalid. TrackDeform3D also receives masks/topology and EE association.','',
      '| Object | Input FPS | Method | Finite nodes | Edge RMSE mm | Point-to-input-cloud mm |','|---|---:|---|---:|---:|---:|']
    for d in sample_results:
        for method,m in d['metrics'].items():
            lines.append(f"| {d['object']} | {d['input_fps']:g} | {method} | {m['finite_fraction']:.1%} | {m['edge_rmse_mm']:.3f} | {m['point_to_surface_mm']:.3f} |")
    lines += ['', 'Point-to-input-cloud distance is not symmetric Chamfer and is not independent material accuracy. TrackDeform3D explicitly optimizes graph length and surface agreement, so these metrics favor its design. It uses native depth; TAPIP3D and plain lifting use 512×288 depth. Additional native-depth lifting retains the same 2D predictions and diagnoses resampling without model inference. This extra diagnostic was added after the first fabric result. GPU timings are single inference calls including their first update, not repeated warmed measurements; model loading, depth lifting and rendering are excluded from recorded core forward time. Hardware differs from CPU graph tracking.']
    matched_file=DOC/'sample_baseline_common_frames.json'
    if matched_file.exists():
        matched=json.loads(matched_file.read_text())
        if matched:
            lines += ['', 'Sensor baselines at common source timestamps (use this table for frequency comparisons):','',
              '| Object | FPS | Method | Timestamps | Finite nodes | Edge RMSE mm | Point-to-cloud mm |','|---|---:|---|---:|---:|---:|---:|']
            for d in matched:
                lines.append(f"| {d['object']} | {d['input_fps']:g} | {d['method']} | {d['common_timestamps']} | {d['finite_fraction']:.1%} | {d['edge_rmse_mm']:.3f} | {d['point_to_surface_mm']:.3f} |")
    timing_file=DOC/'sample_baseline_timings.json'
    if timing_file.exists():
        timings=json.loads(timing_file.read_text())
        if timings:
            lines += ['', '| Object | Input FPS | GPU method | Core throughput FPS | GPU |','|---|---:|---|---:|---|']
            for d in timings:
                lines.append(f"| {d['object']} | {d['input_fps']:g} | {d['method']} | {d['frames_per_core_second']:.2f} | {d['gpu']} |")
    lines += ['', 'GT-2D lifting is an evaluator-only diagnostic. Missing predictions remain failures in PCK; EPE is conditional on finite predictions and is accompanied by coverage. Occluded TAPIP3D errors are stored separately.','', '## DOT C01 material-coordinate diagnostic','']
    dotfile=DOC/'dot_C01_material_diagnostic.json'
    if dotfile.exists():
        d=json.loads(dotfile.read_text())
        lines += [f"Completed first 120 frames, 36 graph nodes, observation-only TrackDeform3D. Mean 3D error: {d['epe3d_mean']:.3f}; median: {d['epe3d_median']:.3f}; P90: {d['epe3d_p90']:.3f}, in released **PLY mesh units**. Mean 2D error: {d['epe2d_256_mean']:.3f} pixels at 256-normalized resolution. Finite output fraction: {d['finite_fraction']:.1%}.", '',
          'Depth and masks are rasterized from the released UV-derived mesh. Material reference uses fixed first-frame triangle IDs and barycentric weights; future predictions are never reassigned to their nearest surface point. This is one privileged-geometry diagnostic, not a real RGB-D sensor benchmark or a method ranking.','',
          'Release inconsistency: C01 correspondence TXT 3D coordinates are exactly half the PLY mesh coordinates. The fixed ×2 conversion was checked on every selected frame; the tracker and evaluation both use PLY units. The metric scale remains unverified. Calibration reprojection P99 is 1.34 source pixels. Other scenes require separate calibration/scale checks.','']
        import plotly.graph_objects as go
        tracks=np.load(OUT/'dot/C01/tracks_and_reference.npz');pred=tracks['coords_world'];gt=tracks['gt_world'];edges=tracks['faces']
        frames=[]
        for t in range(0,len(pred),6):
            frames.append(go.Frame(name=str(t+1),data=[go.Scatter3d(x=gt[t,:,0],y=gt[t,:,1],z=gt[t,:,2],mode='markers',name='Fixed material reference',marker=dict(color='green',size=3)),go.Scatter3d(x=pred[t,:,0],y=pred[t,:,1],z=pred[t,:,2],mode='markers',name='TrackDeform3D',marker=dict(color='red',size=3))]))
        fig=go.Figure(data=frames[0].data,frames=frames)
        fig.update_layout(title='DOT C01: material reference vs prediction (reference-derived geometry)',scene=dict(aspectmode='data'),sliders=[dict(steps=[dict(method='animate',args=[[f.name],dict(mode='immediate',frame=dict(duration=0,redraw=True),transition=dict(duration=0))],label=f.name) for f in frames])])
        fig.write_html(OUT/'dot/C01/material_3d_viewer.html',include_plotlyjs=True)
        roles=DOC/'dot_C01_node_roles.json'
        if roles.exists():
            role_metrics=json.loads(roles.read_text())
            lines += ['Material errors by graph role (descriptive, same single sequence):','',
              '| Role | Nodes | Mean EPE (PLY units) |','|---|---:|---:|']
            for name,value in role_metrics.items():lines.append(f"| {name} | {len(value['nodes'])} | {value['mean']:.3f} |")
            lines += ['', 'Corner nodes have larger errors starting at the first update in this diagnostic. This motivates checking an initialization-to-tracking definition mismatch and whether re-detected geometric corners preserve material identity; it is not yet evidence of a general long-horizon drift mechanism. See `results/3d_audit/dot/C01/material_error_roles.png`.','']
    else:lines.append('Not yet completed.')
    lines += ['## Interpretation limits','',
      '- The original six scenes are development evidence, not a matched material-effect experiment.','- Sample shape agreement cannot prove material identity.','- LSFOdyssey tests geometry sensitivity outside a dedicated cloth setting.','- No forecasting improvement or training-supervision causal claim is supported by this inference-only batch.','',
      '## Artifacts','',
      '- English execution history: `../../EXPERIMENT_LOG.md`.','- Raw predictions, logs, overlays, and interactive views: `../../../results/3d_audit/`.','- Official upstream source and input hashes: `trackdeform_downloads.json`, per-run `audit.json`, and `six_clip_lifting.json`.','']
    (DOC/'RESULTS.md').write_text('\n'.join(lines))
    body=['<!doctype html><meta charset="utf-8"><title>3D tracking audit</title><style>body{font:16px system-ui;max-width:1100px;margin:30px auto;line-height:1.5}pre{white-space:pre-wrap}a{color:#16698c}video{max-width:600px}</style><h1>3D tracking audit</h1>']
    body += ['<p><a href="dot/C01/material_3d_viewer.html">Interactive DOT C01 material reference</a> | <a href="dot/C01/material_reference_overlay.mp4">DOT GT/prediction overlay</a></p>']
    body += ['<img width="100%" src="dot/C01/material_error_roles.png" alt="DOT material error by graph role and frame">']
    body += ['<h2>Existing six clips: estimated 3D comparison</h2><p>Uncalibrated VGGT units; no 3D ground truth.</p><ul>']
    for p in sorted((OUT/'six_clip_lifting').glob('*/comparison_3d.html')):body.append(f'<li><a href="{p.relative_to(OUT)}">{html.escape(p.parent.name)}</a></li>')
    body.append('</ul><h2>LSFOdyssey independent reference overlays</h2><ul>')
    for p in sorted((OUT/'lsfodyssey').glob('*/*/comparison_2d.mp4')):
        name=f'{p.parent.parent.name}/{p.parent.name}';body.append(f'<li>{name}: <a href="{p.relative_to(OUT)}">GT + prediction video</a> | <a href="{(p.parent/"trajectories_3d.html").relative_to(OUT)}">3D trajectories</a></li>')
    body.append('</ul>')
    body.append('<h2>Sensor samples: common-node predictions (no material GT)</h2><ul>')
    for p in sorted((OUT/'sample_baselines').glob('*/*/comparison_2d.mp4')):
        body.append(f'<li><a href="{p.relative_to(OUT)}">{p.parent.parent.name}, {p.parent.name}</a></li>')
    body.append('</ul>')
    if common_rows:body.append('<img width="100%" src="frequency_shape.png" alt="Shape agreement versus input FPS">')
    if (OUT/'sample_baselines/frequency_shape_comparison.png').exists():body.append('<img width="100%" src="sample_baselines/frequency_shape_comparison.png" alt="Common-timestamp sensor shape comparison versus input FPS">')
    for kind in ['fabric','cloth','dlo']:
        clips=list((OUT/'trackdeform'/kind/'official_30fps_rep0').glob('clip_*/tracking_*.mp4'))
        if clips:body.append(f'<p>{kind}: official sample (smoothed visualization; not GT overlay)</p><video controls preload="metadata" src="{html.escape(str(clips[0].relative_to(OUT)))}"></video>')
    body.append('<pre>'+html.escape('\n'.join(lines))+'</pre>');(OUT/'index.html').write_text('\n'.join(body))
    print(f'Report: {len(audits)} TrackDeform3D runs, {len(lsfo)} LSFOdyssey clips',flush=True)


if __name__=='__main__':main()
