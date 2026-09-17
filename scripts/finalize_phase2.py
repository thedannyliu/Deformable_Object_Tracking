"""Evaluate, render and verify the complete phase-two batch; no inference/training."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from datetime import datetime,timezone
import cv2
ROOT=Path(__file__).resolve().parents[1];DOC=ROOT/'docs/experiments/2026-09-16-phase2';BASE=ROOT/'results/3d_audit_phase2'


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
    return h.hexdigest()


def main():
    for script in ['evaluate_dot_phase2.py','evaluate_native_depth_baselines.py','report_phase2.py','render_phase2.py']:
        subprocess.run([sys.executable,str(ROOT/'scripts'/script)],cwd=ROOT,check=True)
    scenes=json.loads((DOC/'dot_gate.json').read_text())['accepted']
    regular=['bilinear','nearest','boundary_aware','estimated'];native=['nearest_native_init','boundary_aware_native_init']
    actual=dict(depth_clips=len(list((BASE/'depth').glob('*/*/metrics.json'))),
        practical_depth_clips=len(list((BASE/'depth').glob('*/*/metrics_native_init.json'))),
        controlled_depth_predictions=sum(len(list((BASE/'depth').glob(f'*/*/{m}/predictions.npz'))) for m in regular),
        practical_depth_predictions=sum(len(list((BASE/'depth').glob(f'*/*/{m}/predictions.npz'))) for m in native),
        dot_graph_predictions=sum(len(list((BASE/'dot').glob(f'*/stride*/{m}/predictions.npz'))) for m in ['official','no_corner_replacement','no_contour_erosion','no_contour_erosion_no_corner_replacement']),
        dot_neural_predictions=sum(len(list((BASE/'dot').glob(f'*/stride*/{m}/predictions.npz'))) for m in ['alltracker','cotracker3_online','tapip3d']))
    expected=dict(depth_clips=20,practical_depth_clips=20,controlled_depth_predictions=80,practical_depth_predictions=40,dot_graph_predictions=len(scenes)*10,dot_neural_predictions=len(scenes)*12)
    media=[]
    for p in (BASE/'depth').glob('*/*/comparison.mp4'):media.append((p,40))
    for p in (BASE/'dot').glob('*/stride*/comparison.mp4'):media.append((p,len(range(0,120,int(p.parent.name[6:])))))
    for p in (BASE/'dot').glob('*/stride1/corner_ablation.mp4'):media.append((p,120))
    for p,frames in media:
        cap=cv2.VideoCapture(str(p));n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));cap.release();assert n==frames,(p,n,frames)
    expected_media=20+5*len(scenes)
    record=dict(expected=expected,completed=actual,complete=actual==expected and len(media)==expected_media,verified_videos=len(media),expected_videos=expected_media,accepted_scenes=scenes,
        limitations='Reference-derived DOT geometry; two scene gate; development clips; adaptive P0b/P2b; no training or forecasting claims.')
    (DOC/'completion.json').write_text(json.dumps(record,indent=2))
    jobs='5837771,5837772,5837787,5837797,5837803,5837813,5837894,5837985,5837986,5838176,5838184,5838287,5838300'
    (DOC/'jobs.psv').write_text(subprocess.check_output(['sacct','-j',jobs,'-X','--parsable2','--format=JobID,State,Elapsed,ExitCode,NodeList'],text=True))
    scripts=['depth_interventions.py','run_controlled_tapip3d.py','run_depth_phase2.py','run_depth_native_init.py','audit_dot_phase2.py','run_dot_phase2_cpu.py','run_dot_phase2_gpu.py','evaluate_dot_phase2.py','evaluate_native_depth_baselines.py','report_phase2.py','render_phase2.py','finalize_phase2.py','resume_depth_phase2.py']
    provenance=dict(recorded_utc=datetime.now(timezone.utc).isoformat(),repository_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        scripts={name:sha(ROOT/'scripts'/name) for name in scripts},prior_input_provenance_sha256=sha(ROOT/'docs/experiments/2026-09-16/provenance.json'),
        dot_reference_sha256={str(p.relative_to(ROOT)):sha(p) for p in (BASE/'dot').glob('*/reference.npz')},
        protocol_sha256=sha(DOC/'PROTOCOL.md'),
        source_context='Snapshot at final evaluation. See Git history and execution log for code additions during the batch; this snapshot is not claimed as every historical job version.',
        run_metadata={str(p.relative_to(ROOT)):json.loads(p.read_text()) for p in sorted(BASE.rglob('run.json'))})
    (DOC/'provenance.json').write_text(json.dumps(provenance,indent=2));print(json.dumps(record),flush=True)
    if not record['complete']:sys.exit(2)


if __name__=='__main__':main()
