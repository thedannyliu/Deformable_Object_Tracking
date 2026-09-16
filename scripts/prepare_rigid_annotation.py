"""Prepare three visually screened DROID rigid controls, without tracker-assisted GT."""
import csv,hashlib,html,json,zipfile
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import av,numpy as np
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]
SPECS=[
 ('rigid_yellow_block','RAIL+d027f2ae+2023-06-22-14h-56m-38s','20521388',40,140,'黃色長方體搬移','黃色長條積木上表面的 3 個實體頂點。用起始影格位置命名，轉動後仍追同一頂點。','Low-texture cuboid; translation, lift and gripper occlusion.'),
 ('rigid_patterned_tray','PennPAL+c5f808b7+2023-06-16-16h-13m-31s','25455306',65,197,'格紋托盒搬移','只標托盒本身：3 個可辨識的盒緣實體角點；或同一塊硬側板上的獨特格紋交點。不要標內部水果或把手。','Textured tray treated as approximately rigid over the selected motion; verify no local bending. Contents excluded.'),
 ('rigid_rubiks_cube','AUTOLab+84bd5053+2023-10-13-20h-18m-36s','24400334',0,100,'魔術方塊放上層架','初始綠色正面與橘色頂面上，3 個能分辨身分的色塊角點。記清是哪一格；建議放大 200%。','Textured cube; lift, viewpoint change and gripper occlusion. No face twisting observed in screening; individual sticker corners retain material identity.')]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 dest=ROOT/'annotations/rigid_reference';prepared=ROOT/'data/rigid_prepared'
 template=(ROOT/'scripts/templates/reference_annotator.html').read_text()
 # Customize only these new pages; preserve all existing annotation protocols.
 template=template.replace('下一取樣（0.2秒）','下一取樣（3 幀）').replace('1000/D.meta.fps','1000/(D.meta.annotation_playback_fps||D.meta.fps)')
 template=template.replace('在同一個清楚的影格點 3–4 個可辨識點。布角、縫線交點、圖案端點都可以。不要選移動的摺痕或無紋理內部。','在共同起始影格選 3 個剛體材料點：實體角點、固定圖案交點。不要選輪廓最左／最右點、反光點或物體中心。')
 metas=[]
 for clip,episode,camera,start,end,title,landmarks,rationale in SPECS:
  folder=prepared/clip;folder.mkdir(parents=True,exist_ok=True);asset=dest/'frames'/clip;asset.mkdir(parents=True,exist_ok=True)
  row=json.loads((ROOT/'data/droid_rigid_candidates'/f'{episode}.json').read_text())
  source=next(x for x in row['download_manifest'] if x['path'].endswith(f'/{camera}.mp4'));src=ROOT/source['path'];assert sha(src)==source['sha256']
  paths=[];mapping=[];arrays=[]
  with av.open(str(src)) as c:
   s=c.streams.video[0];fps=float(s.average_rate);source_wh=[s.width,s.height];total=s.frames
   for i,f in enumerate(c.decode(s)):
    if i<start:continue
    if i>=end:break
    arrays.append(f.reformat(width=960,height=540).to_ndarray(format='rgb24'))
    mapping.append({'frame_id':i-start,'source_frame_id':i,'source_pts':f.pts,'source_time_sec':float(f.pts*f.time_base)})
  rgb=np.stack(arrays);assert len(rgb)==end-start;np.save(folder/'rgb.npy',rgb)
  def save(i):
   p=asset/f'{i:06d}.webp';Image.fromarray(rgb[i]).save(p,format='WEBP',lossless=True,method=0);return str(p.relative_to(dest))
  with ThreadPoolExecutor(max_workers=4) as pool:paths=list(pool.map(save,range(len(rgb))))
  with (folder/'frame_mapping.csv').open('w') as f:
   w=csv.DictWriter(f,fieldnames=list(mapping[0]));w.writeheader();w.writerows(mapping)
  meta={'clip_id':clip,'title':title,'object_group':'approximately_rigid','dataset':'DROID','episode_id':episode,'camera_serial':camera,'camera_type':'external_fixed',
   'source_path':source['path'],'source_sha256':source['sha256'],'source_url':source['url'],'source_attribution':'DROID dataset, https://droid-dataset.github.io/','source_task':row['task'],
   'source_start_frame':start,'source_end_frame_exclusive':end,'source_total_frames':total,'source_wh':source_wh,'working_wh':[960,540],'frames':len(rgb),'fps':fps,
   'source_duration_sec':total/fps,'clip_duration_sec':len(rgb)/fps,'annotation_playback_fps':15,'review_duration_sec':len(rgb)/15,
   'time_interpretation':'fps/source_time_sec use MP4 container PTS, not verified capture time. Trajectory camera timestamps have N+1 rows versus N MP4 frames; exact alignment unresolved. 15fps review is a viewing convenience, not asserted capture time.',
   'sampling':'contiguous source frame interval, no temporal decimation, no spatial crop; whole-frame 1280x720 to 960x540 resize',
   'sparse_stride_frames':3,'recommended_query_frame':0,'recommended_points':3,'reference_status':'unannotated','query_status':'human selection pending','split':'exploratory_dev',
   'query_protocol':'one common query frame selected by human; evaluate strictly after it','annotation_image_format':'lossless WebP of exact prepared RGB; external frame files',
   'embodiment':'real robot manipulation','selection_policy':'language candidates followed by visual screening for point identifiability and short manipulation; no tracker predictions used',
   'selection_rationale':rationale,'suggested_landmarks_zh':landmarks,'comparison_scope':'exploratory rigid controls, not a matched causal test of deformability'}
  protocol=hashlib.sha256((json.dumps(meta,sort_keys=True)+(folder/'frame_mapping.csv').read_text()).encode()).hexdigest();meta['protocol_id']=protocol
  (folder/'metadata.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False))
  payload=json.dumps({'meta':meta,'frames':paths,'external_frames':True,'mapping':mapping,'protocol_id':protocol},ensure_ascii=False).replace('</','<\\/')
  page=template.replace('__PAYLOAD__',payload).replace('<p id="help">','<p>'+html.escape(landmarks)+'</p><p class="muted">播放固定 15fps 方便檢查；每 3 幀標一次。來源秒數是 MP4 時間，不代表真實採集秒數。</p><p id="help">')
  (dest/f'{clip}.html').write_text(page)
  Image.fromarray(rgb[0]).save(dest/f'{clip}.jpg',quality=92)
  # Slow preview keeps every frame, changing only playback timing.
  with av.open(str(dest/f'{clip}_preview_15fps.mp4'),'w') as out:
   s=out.add_stream('libx264',rate=15);s.width=960;s.height=540;s.pix_fmt='yuv420p';s.options={'crf':'20','preset':'fast'}
   for arr in rgb:
    for packet in s.encode(av.VideoFrame.from_ndarray(arr,format='rgb24')):out.mux(packet)
   for packet in s.encode():out.mux(packet)
  metas.append(meta);print(clip,len(rgb),'frames;',3*len(list(range(3,len(rgb),3))+([] if (len(rgb)-1)%3==0 else [len(rgb)-1])),'scheduled labels',flush=True)
 (prepared/'manifest.json').write_text(json.dumps(metas,indent=2,ensure_ascii=False))
 parts=['<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>3 部剛體 tracking 標註</title><style>body{font:17px system-ui;max-width:1000px;margin:30px auto;line-height:1.7;background:#fafafa}article{background:white;border:1px solid #ddd;padding:20px;margin:20px 0}img{width:480px;max-width:100%}a{color:#006b75}video{width:480px;max-width:100%}</style><h1>3 部剛體 tracking 標註</h1><p>每片 3 個物體材料點，起始共同 query 建議 frame 0，每 3 幀一次；合計約 330 筆。原影格全部保留。影片與介面以 15fps 慢速播放方便辨識，這不是經驗證的採集時鐘。</p><p><a href="rigid_3clips_browser.zip">下載全部離線標註包</a> · <a href="QUICKSTART_zh.md">標註說明</a></p>']
 for m in metas:
  c=m['clip_id'];parts.append(f'<article><h2>{html.escape(m["title"])}</h2><video controls preload="none" poster="{c}.jpg" src="{c}_preview_15fps.mp4"></video><p>{m["frames"]} frames；15fps 預覽 {m["review_duration_sec"]:.1f} 秒。</p><p>{html.escape(m["suggested_landmarks_zh"])}</p><p><a href="{c}.html">開始標註</a> · <a href="{c}_browser.zip">下載此片離線包</a></p></article>')
 parts.append('<p>完成後將 queries JSON、reference CSV、工作備份 JSON 放入 annotations/completed/。剛體與布料使用相同評分程式；此 3 片是探索性對照，場景、點數與影格取樣差異仍須在比較中揭露。</p></html>');(dest/'index.html').write_text('\n'.join(parts))
 for m in metas:
  c=m['clip_id']
  with zipfile.ZipFile(dest/f'{c}_browser.zip','w',zipfile.ZIP_STORED) as z:
   for p in [dest/f'{c}.html',dest/f'{c}.jpg',dest/f'{c}_preview_15fps.mp4',dest/'QUICKSTART_zh.md',*sorted((dest/'frames'/c).glob('*.webp'))]:z.write(p,arcname=str(p.relative_to(dest)))
 with zipfile.ZipFile(dest/'rigid_3clips_browser.zip','w',zipfile.ZIP_STORED) as z:
  for p in sorted(dest.rglob('*')):
   if p.is_file() and p.suffix!='.zip':z.write(p,arcname='rigid_reference/'+str(p.relative_to(dest)))
if __name__=='__main__':main()
