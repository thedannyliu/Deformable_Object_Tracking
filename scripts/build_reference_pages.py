"""Package a two-step offline annotation UI; no guessed queries or model proposals."""
import base64,csv,hashlib,io,json,zipfile
from pathlib import Path
import numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
def main():
 dest=ROOT/'annotations/reference_pilot';dest.mkdir(parents=True,exist_ok=True)
 template=(ROOT/'scripts/templates/reference_annotator.html').read_text();manifest=json.loads((ROOT/'data/reference_pilot/manifest.json').read_text())
 for meta in manifest:
  folder=ROOT/'data/reference_pilot'/meta['clip_id'];rgb=np.load(folder/'rgb.npy',mmap_mode='r');mapping=list(csv.DictReader((folder/'frame_mapping.csv').open()));frames=[]
  protocol=hashlib.sha256((json.dumps(meta,sort_keys=True)+(folder/'frame_mapping.csv').read_text()).encode()).hexdigest();meta['protocol_id']=protocol;(folder/'metadata.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
  for fr in rgb:
   buf=io.BytesIO();Image.fromarray(fr).save(buf,format='PNG');frames.append(base64.b64encode(buf.getvalue()).decode())
  payload=json.dumps({'meta':meta,'mapping':mapping,'frames':frames,'protocol_id':protocol},ensure_ascii=False).replace('</','<\\/')
  (dest/(meta['clip_id']+'.html')).write_text(template.replace('__PAYLOAD__',payload));print(meta['clip_id'],flush=True)
 index='''<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>人工 reference 起點</title><style>body{font:18px system-ui;max-width:850px;margin:50px auto;line-height:1.8}a{color:#006b75}li{margin:20px 0}</style><h1>先標這兩段</h1><p>不需安裝軟體。打開標註頁，先選 3–4 個材料點，鎖定 query 後開始標註。若連結只顯示原始碼，請下載 HTML，再用 Chrome／Edge／Firefox 開啟。</p><ul>'''
 for m in manifest:index+=f'<li><a href="{m["clip_id"]}.html">{m["title"]}</a> — {m["frames"]} frames；每 0.2 秒一個取樣，可逐幀加標。</li>'
 index+='</ul><p>第二位標註者只匯入共用 queries JSON，獨立標註。每次離開前下載 reference CSV＋工作備份 JSON。</p><p>詳細操作見同資料夾 QUICKSTART_zh.md。</p></html>';(dest/'index.html').write_text(index)
 with zipfile.ZipFile(ROOT/'annotations/reference_pilot_browser.zip','w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
  for f in sorted(dest.glob('*')):
   if f.is_file():z.write(f,arcname='reference_pilot/'+f.name)
if __name__=='__main__':main()
