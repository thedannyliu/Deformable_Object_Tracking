"""Pinned official Unitree real bimanual towel folding: 4 episodes x 4 cameras."""
import json,urllib.request,hashlib,concurrent.futures
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 info=json.loads((ROOT/'results/unitree_tree.json').read_text());repo=info['repo'];rev=info['revision'];out=ROOT/'data/unitree_fold_towel';out.mkdir(exist_ok=True)
 cameras=['cam_left_high','cam_right_high','cam_left_wrist','cam_right_wrist'];episodes=[0,50,100,150]
 paths=['README.md','meta/info.json','meta/episodes.jsonl','meta/tasks.jsonl']
 for ep in episodes:
  paths.append(f'data/chunk-000/episode_{ep:06d}.parquet')
  paths.extend(f'videos/chunk-000/observation.images.{cam}/episode_{ep:06d}.mp4' for cam in cameras)
 def fetch(p):
  dest=out/p;dest.parent.mkdir(parents=True,exist_ok=True);url=f'https://huggingface.co/datasets/{repo}/resolve/{rev}/{p}'
  if not dest.exists():
   tmp=dest.with_name(dest.name+'.partial')
   with urllib.request.urlopen(url,timeout=120) as r,tmp.open('wb') as f:
    while chunk:=r.read(4*1024*1024):f.write(chunk)
   tmp.rename(dest)
  h=hashlib.sha256(dest.read_bytes()).hexdigest();print(p,dest.stat().st_size,flush=True)
  return {'path':str(dest.relative_to(ROOT)),'url':url,'bytes':dest.stat().st_size,'sha256':h}
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:files=list(pool.map(fetch,paths))
 (out/'download_manifest.json').write_text(json.dumps({'repo':repo,'revision':rev,'episodes':episodes,'selection':'fixed episode IDs 0,50,100,150 before tracking; exploratory acquisition','files':files},indent=2))
if __name__=='__main__':main()
