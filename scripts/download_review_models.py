from pathlib import Path
import urllib.request,hashlib,json
root=Path(__file__).resolve().parents[1]
items=[('facebook/cowtracker','860b85cfb3a63b91780535689c262b3e595b6082','cowtracker_model.pth','cowtracker'),('Yuxihenry/SpatialTrackerV2-Offline','76e275b00f9c57dab71d46544df5255d4538106d','config.json','spatracker_v2'),('Yuxihenry/SpatialTrackerV2-Offline','76e275b00f9c57dab71d46544df5255d4538106d','model.safetensors','spatracker_v2')]
records=[]
for repo,rev,name,dest in items:
 out=root/'checkpoints'/dest/name;url=f'https://huggingface.co/{repo}/resolve/{rev}/{name}'
 out.parent.mkdir(parents=True,exist_ok=True)
 if not out.exists():
  print('DOWNLOAD',url,flush=True)
  urllib.request.urlretrieve(url,str(out)+'.partial');Path(str(out)+'.partial').replace(out)
 h=hashlib.sha256()
 with out.open('rb') as f:
  for b in iter(lambda:f.read(8*1024*1024),b''):h.update(b)
 records.append(dict(repo=repo,revision=rev,url=url,path=str(out.relative_to(root)),bytes=out.stat().st_size,sha256=h.hexdigest()))
 print('COMPLETE',name,out.stat().st_size,flush=True)
(root/'docs/experiments/2026-09-17-review/model_downloads.json').write_text(json.dumps(records,indent=2))
