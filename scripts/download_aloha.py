"""Download the small public LeRobot towel release at a pinned revision."""
import hashlib,json,urllib.request,concurrent.futures
from pathlib import Path
REPO='lerobot/aloha_static_towel'
ROOT=Path(__file__).resolve().parents[1]
def get_json(url):
 with urllib.request.urlopen(url,timeout=60) as r:return json.load(r)
def main():
 rev=get_json('https://huggingface.co/api/datasets/'+REPO)['sha']
 tree=get_json(f'https://huggingface.co/api/datasets/{REPO}/tree/{rev}?recursive=true&limit=1000')
 out=ROOT/'data/aloha_static_towel';out.mkdir(parents=True,exist_ok=True)
 def fetch(e):
  path=out/e['path'];path.parent.mkdir(parents=True,exist_ok=True)
  url=f'https://huggingface.co/datasets/{REPO}/resolve/{rev}/'+e['path']
  if not path.exists() or path.stat().st_size!=e['size']:
   tmp=path.with_name(path.name+'.partial')
   with urllib.request.urlopen(url,timeout=120) as r,tmp.open('wb') as f:
    while chunk:=r.read(4*1024*1024):f.write(chunk)
   assert tmp.stat().st_size==e['size'];tmp.rename(path)
  h=hashlib.sha256()
  with path.open('rb') as f:
   while chunk:=f.read(4*1024*1024):h.update(chunk)
  print(e['path'],e['size'],flush=True)
  return {'path':str(path.relative_to(ROOT)),'url':url,'bytes':e['size'],'sha256':h.hexdigest()}
 with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
  files=list(ex.map(fetch,[e for e in tree if e['type']=='file']))
 (out/'download_manifest.json').write_text(json.dumps({'repo':REPO,'revision':rev,'files':files},indent=2))
if __name__=='__main__':main()
