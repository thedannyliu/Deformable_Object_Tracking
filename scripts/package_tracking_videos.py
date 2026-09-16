"""Organize the current six-clip comparison for standalone Google Drive upload."""
import csv,hashlib,json,shutil,zipfile
from pathlib import Path
from pptx import Presentation
ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'results/video_upload';FOLDER=DEST/'Tracking_Audit_Videos';SHARE=ROOT/'results/presentation_v3/sharing'
CLIPS=[
 ('aloha_high_ep000_5to10','01_Deformable','01_ALOHA_Towel','ALOHA_Towel'),
 ('youtube_cloth','01_Deformable','02_Shirt_Folding','Shirt_Folding'),
 ('youtube_wipe_table','01_Deformable','03_Table_Wiping','Table_Wiping'),
 ('rigid_yellow_block','02_Rigid','01_Yellow_Block','Yellow_Block'),
 ('rigid_patterned_tray','02_Rigid','02_Patterned_Tray','Patterned_Tray'),
 ('rigid_rubiks_cube','02_Rigid','03_Rubiks_Cube','Rubiks_Cube')]
METHODS=[('vggt_tapip3d_progressive','01','VGGT_TAPIP3D_Progressive'),('vggt_tapip3d_continuous','02','VGGT_TAPIP3D_Continuous'),('cotracker3_online','03','CoTracker3_Online'),('bootstapir','04','BootsTAPIR'),('alltracker','05','AllTracker'),('uniform_support','06','Uniform64_TAPIP3D_Progressive'),('dino_support','07','DINO64_TAPIP3D_Progressive')]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 FOLDER.mkdir(parents=True,exist_ok=True);manifest=json.load(open(ROOT/'results/tracker_comparison_jobs.json'));methods={m['id']:m for m in manifest['methods']};media=json.load(open(ROOT/'results/presentation_v3/embedded_media_manifest.json'));counter={};pptmap={}
 for r in media:
  s=r['slide'];counter[s]=counter.get(s,0)+1;pptmap[r['source']]=f'S{s:02d}_{counter[s]:02d}'
 rows=[]
 def copy_video(src,clip,group,directory,method,label,kind,fps,number,metrics=None):
  relative=str(src.relative_to(ROOT));pid=pptmap.get(relative,'');suffix=f'__{pid}' if pid else ''
  filename=f'{number}_{label}__{method}__{kind}{suffix}.mp4';dest=FOLDER/group/directory/filename;dest.parent.mkdir(parents=True,exist_ok=True)
  source_sha=sha(src)
  if not dest.exists():shutil.copy2(src,dest)
  assert sha(dest)==source_sha,(dest,'existing copy differs; refusing overwrite')
  rows.append({'group':group,'clip':clip,'method':method,'version':kind,'playback_fps':fps,'ppt_video_id':pid,'relative_path':str(dest.relative_to(FOLDER)),'source_path':relative,'bytes':dest.stat().st_size,'sha256':source_sha,'delta_avg_percent':round(metrics['delta_avg']*100,4) if metrics else '', 'average_jaccard_percent':round(metrics['average_jaccard']*100,4) if metrics else '', 'gt_relationship':'same human material points' if metrics else 'separate human landmarks; no auto-point correspondence'})
 for clip,group,directory,label in CLIPS:
  for mid,number,method in METHODS:
   run=ROOT/methods[mid]['runs'][clip]['path'];m=json.load(open(run/'reference_metrics.json'));ov=json.load(open(run/'overlay_manifest.json'))
   copy_video(run/'reference_labeled_overlay.mp4',clip,group,directory,method,label,'GT_Pred__Review_2fps',2,number,m)
   copy_video(run/'reference_overlay.mp4',clip,group,directory,method,label,f'GT_Pred__Full_Source_{ov["full_fps"]:g}fps',ov['full_fps'],number,m)
  auto=ROOT/methods['dino_support']['runs'][clip]['automatic_run'];copy_video(auto/'automatic_overlay_15fps.mp4',clip,group,directory,'DINO_Auto_VGGT_TAPIP3D',label,'Auto_and_Separate_GT__Review_15fps',15,'08')
  print(clip,'15 videos copied and SHA256 verified',flush=True)
 assert len(rows)==90
 with (FOLDER/'VIDEO_INDEX.csv').open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.DictWriter(f,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
 with (FOLDER/'PPT_VIDEO_MAP.csv').open('w',newline='',encoding='utf-8-sig') as f:
  writer=csv.DictWriter(f,fieldnames=['ppt_video_id','relative_path','clip','method']);writer.writeheader();writer.writerows({k:r[k] for k in writer.fieldnames} for r in sorted(rows,key=lambda x:x['ppt_video_id']) if r['ppt_video_id'])
 readme='''# Tracking Audit Videos — Google Drive upload

This folder contains 90 MP4s from the current six-clip audit. Upload this entire folder to Google Drive after extracting the ZIP. Share the folder alongside the lightweight PPT.

## Folder layout

- 01_Deformable/
  - 01_ALOHA_Towel/
  - 02_Shirt_Folding/
  - 03_Table_Wiping/
- 02_Rigid/
  - 01_Yellow_Block/
  - 02_Patterned_Tray/
  - 03_Rubiks_Cube/

Each clip folder contains 15 videos: seven model/settings × two viewing versions, plus one DINO automatic-query overlay.

## Which videos to watch

Start with files containing `GT_Pred__Review_2fps`: these show annotated frames slowly and are the same 42 GT review videos used in the presentation. Green rings are human GT/query points, pink crosses are predicted-visible points, gray crosses are predicted-hidden points. Human GT is never interpolated.

`GT_Pred__Full_Source_*fps` retains the complete frame timeline and the source MP4 playback rate. DROID 60fps is container playback timing; it is not a verified real-time capture clock.

`DINO_Auto...Auto_and_Separate_GT__Review_15fps` shows automatically selected points alongside separate human landmarks. These are DIFFERENT material points; no automatic-point GT accuracy is implied. Colored dots are automatic tracks; green rings show human reference only on annotated frames. Filled auto dots are model-marked moving, not necessarily correct.

## Methods

01 VGGT + TAPIP3D progressive
02 VGGT + TAPIP3D continuous
03 CoTracker3 online
04 BootsTAPIR
05 AllTracker
06 Uniform64 support + VGGT/TAPIP3D progressive (score unchanged human probes)
07 DINO64 support + VGGT/TAPIP3D progressive (score unchanged human probes)
08 DINO automatic-only + VGGT/TAPIP3D progressive (qualitative only)

DINO extraction is a paper-inspired adaptation, not the unreleased official TraceExtract pipeline. Uniform64 and DINO64 are support ablations, not independent tracker architectures.

## Presentation mapping

`S08_01` means slide 8, the leftmost video in the full 23-slide deck; `_02` is the middle and `_03` the right. These IDs appear in the filenames and below the static posters in the lightweight full deck. `PPT_VIDEO_MAP.csv` maps all 48 PPT videos to their descriptive paths. Full-source-rate videos are additional inspection material and have no slide ID.

`VIDEO_INDEX.csv` lists all 90 videos, model names, version, playback rate, source experiment path, paired-reference scores when applicable, sizes and SHA256 checksums. The scores are the same for full and review versions because only playback differs.

No video has been re-encoded or altered. All copied MP4 hashes match the scored source artifacts. Original experiment outputs and the full embedded-video PPT are preserved.
'''
 (FOLDER/'README_EN.md').write_text(readme)
 (FOLDER/'README_zh.md').write_text('''# 上傳與觀看說明

請完整解壓 ZIP，將 `Tracking_Audit_Videos` 整個資料夾上傳 GDrive。資料夾按 Deformable／Rigid → 影片名稱分類，每部有 15 支，共 90 支。

優先看檔名含 `GT_Pred__Review_2fps` 的影片：只顯示已標註影格、慢速比較 GT 與 prediction。`Full_Source_*fps` 是完整影格、來源 MP4 播放速率；其中 DROID 的 60fps 不代表已驗證的真實採集時間。

`DINO_Auto...Auto_and_Separate_GT` 是自動點與另外標註的人工點並列顯示，兩者沒有材料點配對；不能從此影片取得自動點的 GT 準確率。

每支影片檔名標有模型與版本。檔名最後的 `S08_01` 表示完整簡報第 8 頁左邊第一支，`_02` 是中間，`_03` 是右邊。輕量全頁 PPT 封面下有對應 ID。`PPT_VIDEO_MAP.csv` 對應 48 支簡報影片，`VIDEO_INDEX.csv` 是完整 90 支影片清單。

影片沒有重壓縮，內容與原實驗一致。建議 Slack 提供兩個 GDrive 連結：輕量 PPT ＋ 這個影片資料夾；觀眾可依片段與模型選看。檔案沒有預設 GDrive 超連結，上傳後可再把資料夾網址加到簡報。
''')
 # Update the poster deck to use searchable IDs rather than obsolete short filenames.
 poster=SHARE/'Trackers_Audit_EN_6clips_Posters.pptx';prs=Presentation(poster)
 for slide in prs.slides:
  for shape in slide.shapes:
   if shape.has_text_frame:
    for paragraph in shape.text_frame.paragraphs:
     for run in paragraph.runs:
      if run.text.startswith('Video: S') and run.text.endswith('.mp4'):run.text='Video ID: '+run.text[7:-4]+' (see PPT_VIDEO_MAP.csv)'
   descr=shape._element.find('.//{http://schemas.openxmlformats.org/presentationml/2006/main}cNvPr')
   if descr is not None and descr.get('descr','').startswith('Static poster. Video file: overlay_videos/'):
    old=Path(descr.get('descr').split('overlay_videos/')[1]).stem
    match=next(r for r in rows if r['ppt_video_id']==old);descr.set('descr','Static poster. Video: Tracking_Audit_Videos/'+match['relative_path'])
  if slide.has_notes_slide:slide.notes_slide.notes_text_frame.text += '\nOrganized companion folder: Tracking_Audit_Videos. Use PPT_VIDEO_MAP.csv to map slide video IDs to named MP4 files.'
 prs.save(poster)
 assert len(Presentation(poster).slides)==23
 with zipfile.ZipFile(poster) as z:assert z.testzip() is None and not any(n.endswith('.mp4') for n in z.namelist())
 # Use STORE: MP4s are already compressed; re-compressing the ZIP adds little benefit.
 archive=DEST/'Tracking_Audit_Videos.zip'
 with zipfile.ZipFile(archive,'w',zipfile.ZIP_STORED) as z:
  for path in sorted(FOLDER.rglob('*')):
   if path.is_file():z.write(path,arcname='Tracking_Audit_Videos/'+str(path.relative_to(FOLDER)))
 with zipfile.ZipFile(archive) as z:
  assert z.testzip() is None;assert len([x for x in z.namelist() if x.endswith('.mp4')])==90
  for r in rows:assert hashlib.sha256(z.read('Tracking_Audit_Videos/'+r['relative_path'])).hexdigest()==r['sha256']
 val={'clips':6,'videos':90,'per_clip':15,'paired_review_2fps':42,'paired_full_timeline':42,'automatic_review_15fps':6,'ppt_mapped_videos':48,'all_copies_and_zip_entries_match_source_sha256':True,'total_mp4_bytes':sum(r['bytes'] for r in rows),'zip_bytes':archive.stat().st_size,'zip_path':str(archive.relative_to(ROOT)),'lightweight_poster_ppt_bytes':poster.stat().st_size}
 (DEST/'package_validation.json').write_text(json.dumps(val,indent=2));print(json.dumps(val,indent=2))
 # Point sharing instructions at the organized upload package.
 (SHARE/'README_zh.md').write_text('''# 建議分享方式

主要簡報：`Trackers_Audit_EN_6clips_Core.pptx`（7 頁，約 0.83 MB）。
完整頁面但無內嵌影片：`Trackers_Audit_EN_6clips_Posters.pptx`（23 頁，約 6 MB）。每张影片封面下有 Video ID。

最新且完整的影片包：專案 `results/video_upload/Tracking_Audit_Videos.zip`。完整解壓後上傳 `Tracking_Audit_Videos` 資料夾；按 Deformable／Rigid → 影片名稱分好，共 90 支影片。請使用其中 `PPT_VIDEO_MAP.csv` 對照封面的 Video ID。

本資料夾原先的 `Trackers_Audit_Overlay_Videos.zip` 是較早的 48 支短檔名包；新分享請用上面的分類完整包。

原始含內嵌影片的 PPT 保留在上一層。尚未在使用者 GDrive 實際測試開啟。
''')
if __name__=='__main__':main()
