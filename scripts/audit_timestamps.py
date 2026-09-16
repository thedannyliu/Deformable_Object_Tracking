"""Compare decoded DROID video length with capture timestamp rows, without guessing alignment."""
import json,h5py,av
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 rows=[];inventory={r['path']:r for r in json.loads((ROOT/'results/data_inspection/droid_inventory.json').read_text())}
 for p in (ROOT/'data/droid_cloth_subset').glob('*/metadata*.json'):
  m=json.loads(p.read_text())
  with h5py.File(p.parent/'trajectory.h5') as f:
   for role in ['ext1','ext2','wrist']:
    serial=m[role+'_cam_serial'];ts=f['observation/timestamp/cameras/'+serial+'_estimated_capture'][:]
    path=str((p.parent/'recordings/MP4'/f'{serial}.mp4').relative_to(ROOT));v=inventory[path]
    rows.append({'episode_id':p.parent.name,'camera':role,'decoded_frames':v['frames'],'trajectory_rows':len(ts),'length_matches':v['frames']==len(ts),'mp4_fps':float(v['avg_rate'].split('/')[0])/float(v['avg_rate'].split('/')[1]) if '/' in v['avg_rate'] else float(v['avg_rate']),
    'capture_elapsed_sec':float((ts[-1]-ts[0])/1000),'capture_rate_estimate':float((len(ts)-1)/((ts[-1]-ts[0])/1000)),'alignment_status':'unverified; do not assume frame-row identity'})
 (ROOT/'results/droid_time_audit.json').write_text(json.dumps(rows,indent=2));print('Mismatched lengths:',sum(not r['length_matches'] for r in rows),'/',len(rows))
if __name__=='__main__':main()
