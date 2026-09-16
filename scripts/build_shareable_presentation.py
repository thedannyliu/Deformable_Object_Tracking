"""Create small, editable sharing decks; keep original MP4 bytes in a companion ZIP."""
import csv,hashlib,json,zipfile
from pathlib import Path
from PIL import Image
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from lxml import etree
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'results/presentation_v3';OUT=SRC/'sharing'
NS={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main','p14':'http://schemas.microsoft.com/office/powerpoint/2010/main'}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def check(path,count):
 prs=Presentation(path);assert len(prs.slides)==count
 with zipfile.ZipFile(path) as z:
  assert z.testzip() is None
  assert not any(n.endswith('.mp4') for n in z.namelist())
  for n in z.namelist():
   if n.endswith('.rels'):
    rels=etree.fromstring(z.read(n));assert not any(r.get('Type','').endswith(('/video','/media')) for r in rels)
   if n.startswith('ppt/slides/slide') and n.endswith('.xml'):
    root=etree.fromstring(z.read(n));assert not root.findall('.//a:videoFile',NS) and not root.findall('.//p14:media',NS)
 return {'path':str(path.relative_to(ROOT)),'slides':count,'bytes':path.stat().st_size,'embedded_videos':0,'zip_integrity':'passed','pptx_reopen':'passed'}
def main():
 OUT.mkdir(exist_ok=True);source=SRC/'Trackers_Audit_EN_6clips.pptx';originalsha=sha(source);prs=Presentation(source);media=json.load(open(SRC/'embedded_media_manifest.json'));mapping=[];removed=0
 with zipfile.ZipFile(source) as z:media_bytes=sum(x.file_size for x in z.infolist() if x.filename.endswith('.mp4'))
 for number,slide in enumerate(prs.slides,1):
  entries=[r for r in media if r['slide']==number]
  for position,entry in enumerate(entries,1):
   shape=next(s for s in slide.shapes if s.shape_id==entry['shape_id']);el=shape._element;assert el.findall('.//a:videoFile',NS)
   # Keep the existing image relationship and geometry, convert the movie into a normal picture.
   for expression in ['.//a:videoFile','.//p14:media','.//a:hlinkClick']:
    for item in el.findall(expression,NS):
     if expression.endswith('hlinkClick') and item.get('action')!='ppaction://media':continue
     item.getparent().remove(item)
   filename=f'S{number:02d}_{position:02d}.mp4';shape.name=f'Poster for {filename}'
   el.find('.//p:cNvPr',NS).set('descr',f'Static poster. Video file: overlay_videos/{filename}')
   box=slide.shapes.add_textbox(Inches(.68+(position-1)*4.18),Inches(6.86),Inches(3.93),Inches(.19));tf=box.text_frame;tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
   run=tf.paragraphs[0].add_run();run.text=f'Video: {filename}';run.font.name='Arial';run.font.size=Pt(9);run.font.color.rgb=RGBColor.from_string('647582')
   src=ROOT/entry['source'];assert sha(src)==entry['sha256'];mapping.append({'slide':number,'position_left_to_right':position,'filename':filename,'source':entry['source'],'bytes':entry['bytes'],'sha256':entry['sha256']});removed+=1
  if entries:
   for timing in slide._element.findall('p:timing',NS):slide._element.remove(timing)
   for rid,rel in list(slide.part.rels.items()):
    if rel.reltype.endswith(('/video','/media')):slide.part.drop_rel(rid)
   for shape in slide.shapes:
    if not shape.has_text_frame:continue
    for paragraph in shape.text_frame.paragraphs:
     for run in paragraph.runs:
      run.text=run.text.replace('click videos in desktop PowerPoint Slide Show.','static posters; videos are in the companion folder.')
  if slide.has_notes_slide:
   nf=slide.notes_slide.notes_text_frame
   nf.text += '\nSharing edition: movie objects are static posters. Companion filenames map to this slide in overlay_videos/VIDEO_INDEX.csv. The original full deck retains embedded videos.'
 assert removed==48
 poster=OUT/'Trackers_Audit_EN_6clips_Posters.pptx';prs.core_properties.title='Tracking Audit | Six Clips | Static Posters';prs.save(poster)
 for i in range(len(prs.slides)-1,6,-1):
  sid=prs.slides._sldIdLst[i];prs.part.drop_rel(sid.rId);prs.slides._sldIdLst.remove(sid)
 prs.core_properties.title='Tracking Audit | Six Clips | Core Results';core=OUT/'Trackers_Audit_EN_6clips_Core.pptx';prs.save(core)
 # Matching static core PDF from the already inspected source layout previews.
 pages=[Image.open(SRC/'previews'/f'slide_{i:02d}.jpg').convert('RGB') for i in range(1,8)];pages[0].save(OUT/'Trackers_Audit_EN_6clips_Core_Preview.pdf',save_all=True,append_images=pages[1:],resolution=180)
 index=OUT/'VIDEO_INDEX.csv'
 with index.open('w',newline='') as f:
  writer=csv.DictWriter(f,fieldnames=list(mapping[0]));writer.writeheader();writer.writerows(mapping)
 readme=OUT/'README_zh.md';readme.write_text('''# GDrive 分享版本

建議上傳 `Trackers_Audit_EN_6clips_Core.pptx` 作主要討論簡報（7 頁）；想保留全部頁面則上傳 `Trackers_Audit_EN_6clips_Posters.pptx`（23 頁）。兩份都是可編輯 PPT，沒有內嵌影片。

原始含 48 支影片的完整 PPT 留在上一層，適合下載後用桌面 PowerPoint 播放。

影片分享：下載並完整解壓 `Trackers_Audit_Overlay_Videos.zip`，將解壓出的 `overlay_videos` 資料夾上傳到 Google Drive，分享資料夾連結。每支影片是原始 overlay MP4，沒有重新壓縮；檔名 `S08_01.mp4` 表示完整版第 8 頁左邊第一支。`VIDEO_INDEX.csv` 記錄每支影片對應的實驗路徑、大小與 SHA256。Posters PPT 中每張封面下方有對應檔名。

簡報目前沒有 GDrive 影片超連結，因為尚未提供上傳後的網址。可在 Slack 並列主簡報連結與影片資料夾連結。若要直接在 Google Slides 播放：把輕量 PPT 開成 Slides，再透過「插入 → 影片 → Google Drive」選少量代表影片；確認觀眾也有影片存取權。

PDF 是已檢查版面產生的靜態預覽，非原生 Office 轉檔。尚未在使用者的 GDrive 帳號實際測試開啟。
''')
 archive=OUT/'Trackers_Audit_Overlay_Videos.zip'
 with zipfile.ZipFile(archive,'w',zipfile.ZIP_STORED) as z:
  z.write(index,arcname='overlay_videos/VIDEO_INDEX.csv');z.write(readme,arcname='overlay_videos/README_zh.md')
  for row in mapping:z.write(ROOT/row['source'],arcname='overlay_videos/'+row['filename'])
 checks=[check(core,7),check(poster,23)]
 # The core deck still contains editable tables/text and exactly the same substantive slide text.
 original=Presentation(source);cp=Presentation(core)
 for i in range(7):
  text=lambda s:[x.text for x in s.shapes if x.has_text_frame]
  assert text(original.slides[i])==text(cp.slides[i])
 pp=Presentation(poster)
 for i in range(23):
  orig_img=[etree.tostring(x._element.find('.//a:blip',NS)) for x in original.slides[i].shapes if x._element.find('.//a:blip',NS) is not None]
  new_img=[etree.tostring(x._element.find('.//a:blip',NS)) for x in pp.slides[i].shapes if x._element.find('.//a:blip',NS) is not None]
  assert orig_img==new_img,(i,'image references changed')
 with zipfile.ZipFile(archive) as z:
  assert z.testzip() is None
  for row in mapping:assert hashlib.sha256(z.read('overlay_videos/'+row['filename'])).hexdigest()==row['sha256']
 assert sha(source)==originalsha
 validation={'original_bytes':source.stat().st_size,'embedded_mp4_bytes':media_bytes,'original_unchanged':True,'editable_core_slide_text_preserved':True,'poster_images_preserved':True,'original_mp4_hashes_preserved':True,'video_count':48,'files':checks,'video_zip_bytes':archive.stat().st_size,'gdrive_upload_test':'not performed; local package validation only'}
 (OUT/'sharing_validation.json').write_text(json.dumps(validation,indent=2));print(json.dumps(validation,indent=2))
if __name__=='__main__':main()
