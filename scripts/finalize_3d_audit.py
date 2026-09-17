"""Refresh review artifacts from finished jobs, explicitly recording missing outputs."""
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]


def main():
    for kind in ['fabric','cloth']:
        if len(list((ROOT/'results/3d_audit/sample_baselines'/kind).glob('*/shape_comparison.json')))==4:
            subprocess.run([sys.executable,str(ROOT/'scripts/run_sample_baselines.py'),'--object',kind,'--rescore-only'],cwd=ROOT,check=True)
    for script in ['render_3d_audit_overlays.py','render_sample_comparisons.py','plot_dot_material_errors.py',
                   'summarize_3d_diagnostics.py','record_3d_provenance.py','build_3d_audit_report.py']:
        subprocess.run([sys.executable,str(ROOT/'scripts'/script)],cwd=ROOT,check=True)
    base=ROOT/'results/3d_audit'
    expected={'lsfodyssey':20,'sensor_baseline_settings':8,'trackdeform_runs':15,'six_clip_lifts':12,'dot_material_diagnostics':1}
    actual=dict(lsfodyssey=len(list((base/'lsfodyssey').glob('*/*/metrics.json'))),
        sensor_baseline_settings=len(list((base/'sample_baselines').glob('*/*/shape_comparison.json'))),
        trackdeform_runs=len(list((base/'trackdeform').glob('*/*/audit.json'))),
        six_clip_lifts=len(list((base/'six_clip_lifting').glob('*/*/predictions.npz'))),
        dot_material_diagnostics=len(list((base/'dot').glob('*/audit.json'))))
    complete=actual==expected
    record=dict(expected=expected,completed=actual,complete=complete,
        scope='First inference batch only. Scientific limitations and planned measurements not yet performed remain in RUNBOOK.md and RESULTS.md. No training.')
    (ROOT/'docs/experiments/2026-09-16/completion.json').write_text(json.dumps(record,indent=2))
    print(json.dumps(record),flush=True)
    if not complete:sys.exit(2)


if __name__=='__main__':main()
