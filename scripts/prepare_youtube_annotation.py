"""Full YouTube-source videos: native frame sequence, shared 960px RGB inputs and lossless browser assets."""
import argparse,csv,hashlib,html,json,zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import deque
import av,numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
TITLES={'cloth':'上衣摺疊（cloth.mp4）','wipe_table':'抹布擦桌','hoodie':'連帽衣操作','pant':'褲子操作'}
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--clips',nargs='+',default=['cloth','wipe_table','hoodie','pant']);args=parser.parse_args()
 dest=ROOT/'annotations/youtube';dest.mkdir(parents=True,exist_ok=True);prepared=ROOT/'data/youtube_prepared';prepared.mkdir(exist_ok=True)
 template=(ROOT/'scripts/templates/reference_annotator.html').read_text();metas=[]
 for name in args.clips:
  src=ROOT/'data/youtube'/f'{name}.mp4';clip=f'youtube_{name}';folder=prepared/clip;folder.mkdir(exist_ok=True);asset=dest/'frames'/clip;asset.mkdir(parents=True,exist_ok=True)
  sha=hashlib.sha256(src.read_bytes()).hexdigest();mapping=[];paths=[];pending=deque()
  def save_frame(arr,path):Image.fromarray(arr).save(path,format='WEBP',lossless=True,method=0)
  with av.open(str(src)) as c,ThreadPoolExecutor(max_workers=6) as pool:
   s=c.streams.video[0];fps=float(s.average_rate);n=s.frames;source_wh=[s.width,s.height];w=min(960,s.width);h=round(s.height*w/s.width)
   rgb=np.lib.format.open_memmap(folder/'rgb.npy',mode='w+',dtype=np.uint8,shape=(n,h,w,3))
   for i,f in enumerate(c.decode(s)):
    assert i<n,'header frame count mismatch'
    arr=f.reformat(width=w,height=h).to_ndarray(format='rgb24');rgb[i]=arr
    out=asset/f'{i:06d}.webp';pending.append(pool.submit(save_frame,arr,out));paths.append(str(out.relative_to(dest)))
    if len(pending)>=18:pending.popleft().result()
    mapping.append({'frame_id':i,'source_frame_id':i,'source_pts':f.pts,'source_time_sec':float(f.pts*f.time_base)})
   while pending:pending.popleft().result()
   assert len(mapping)==n;rgb.flush();del rgb
  ts=np.array([r['source_time_sec'] for r in mapping]);assert np.all(np.diff(ts)>0)
  with (folder/'frame_mapping.csv').open('w') as f:
   writer=csv.DictWriter(f,fieldnames=list(mapping[0]));writer.writeheader();writer.writerows(mapping)
  meta={'clip_id':clip,'title':TITLES[name],'source_path':str(src.relative_to(ROOT)),'source_sha256':sha,'source_url':None,'source_attribution':'user-provided local video; original URL and license not provided',
   'source_start_frame':0,'source_end_frame_exclusive':n,'source_wh':source_wh,'working_wh':[w,h],'frames':n,'fps':fps,'source_duration_sec':n/fps,
   'sampling':'all decoded frames in original order, no temporal subsampling or cropping; resized to 960px width with aspect preserved',
   'time_interpretation':'source playback time only; original recording speed and editing unknown',
   'reference_status':'unannotated','query_status':'human selection pending','split':'exploratory_dev',
   'sparse_stride_frames':max(1,round(fps*.2)),'query_protocol':'one common query frame selected by human; evaluate strictly after it',
   'annotation_image_format':'lossless WebP of exact prepared RGB; external frame files','embodiment':'human demonstration; not robot action-labeled data'}
  protocol=hashlib.sha256((json.dumps(meta,sort_keys=True)+(folder/'frame_mapping.csv').read_text()).encode()).hexdigest();meta['protocol_id']=protocol
  (folder/'metadata.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False));payload=json.dumps({'meta':meta,'frames':paths,'external_frames':True,'mapping':mapping,'protocol_id':protocol},ensure_ascii=False).replace('</','<\\/')
  (dest/f'{clip}.html').write_text(template.replace('__PAYLOAD__',payload));metas.append(meta);print(clip,n,f'{n/fps:.2f}s',flush=True)
  # Each completed movie is immediately usable while the rest are still prepared.
  write_index(dest,metas)
  with zipfile.ZipFile(dest/f'{clip}_browser.zip','w',zipfile.ZIP_STORED) as z:
   z.write(dest/f'{clip}.html',arcname=f'{clip}/{clip}.html')
   if (dest/'QUICKSTART_zh.md').exists():z.write(dest/'QUICKSTART_zh.md',arcname=f'{clip}/QUICKSTART_zh.md')
   for path in sorted(asset.glob('*.webp')):z.write(path,arcname=f'{clip}/'+str(path.relative_to(dest)))
 (prepared/'manifest.json').write_text(json.dumps(metas,indent=2,ensure_ascii=False));write_index(dest,metas)
def write_index(dest,metas):
 parts=['<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>YouTube 人工標註</title><style>body{font:18px system-ui;max-width:960px;margin:40px auto;line-height:1.8}a{color:#006b75}li{margin:20px 0}</style><h1>YouTube 素材標註</h1><p>保留完整影片、原始 30fps 影格；標註與模型共用 960×540 工作影像。建議先標 cloth 或 wipe_table。這批是人類操作示範，沒有 robot actions。</p><p>在 PACE 可打開 HTML；下載到自己的電腦請取各影片 ZIP，完整解壓後打開裡面的 HTML。圖片按需讀取，必須保留 frames 資料夾。</p><ul>']
 for m in metas:
  clip=m['clip_id'];parts.append(f'<li><a href="{clip}.html">{html.escape(m["title"])}</a> · {m["source_duration_sec"]:.2f} 秒，{m["frames"]} frames · <a href="{clip}_browser.zip">下載此片離線標註包</a></li>')
 parts.append('</ul><p>先在共同 query 影格選好 p0–p3 並鎖定，再逐點標註；「換下一個點，回起點」會保留其他點的標註。看不到原材料點就標遮擋，不確定身分則標 ambiguous。</p><p>完成後匯出 queries JSON、reference CSV、工作備份 JSON，放入 annotations/completed/。詳見 QUICKSTART_zh.md。</p></html>');(dest/'index.html').write_text('\n'.join(parts))
if __name__=='__main__':main()
