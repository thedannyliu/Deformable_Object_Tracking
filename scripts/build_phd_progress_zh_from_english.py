"""Translate the latest English deck into Traditional Chinese without changing evidence."""
import hashlib,html,io,json,math,re,zipfile
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE_TYPE
from pptx.enum.dml import MSO_FILL_TYPE
from pptx.oxml.xmlchemy import OxmlElement
from fontTools.ttLib import TTFont

ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'results/phd_progress_20260917_english'
DEST=ROOT/'results/phd_progress_20260917_zh_TW'
DOC=ROOT/'docs/experiments/2026-09-17-review/zh_TW'
for p in [DEST,DEST/'previews',DEST/'assets']:p.mkdir(parents=True,exist_ok=True)
source=SRC/'Deformable_Tracking_PhD_Progress_EN.pptx'
prs=Presentation(source);translations=json.loads((DOC/'slide_translations.json').read_text());notes=json.loads((DOC/'speaker_notes.json').read_text())
FONT='/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc';BOLD='/usr/share/fonts/google-noto-cjk/NotoSansCJK-Bold.ttc'
FACE='Noto Sans CJK TC';S=144;W,H=1920,1080
layout=[];source_media=[];titles=[]
def cjk(s):return bool(re.search('[\u3400-\u9fff]',s))
def font(size,bold=False):return ImageFont.truetype(BOLD if bold else FONT,round(size*2),index=3)
def wrap(value,size,bold,width):
 f=font(size,bold);lines=[]
 for para in value.split('\n'):
  cur=''
  for token in re.findall(r'[A-Za-z0-9_./%+−≥≤=×→δμτ@:-]+|\s+|.',para):
   proposed=cur+token
   if cur and f.getlength(proposed)>width*S:lines.append(cur.rstrip());cur=token.lstrip()
   else:cur=proposed
  lines.append(cur.rstrip())
 return lines

def setfont(p,size,bold,color=None):
 p.font.name=FACE;p.font.size=Pt(size);p.font.bold=bold
 if color:p.font.color.rgb=RGBColor.from_string(color)
 rpr=p._p.get_or_add_pPr().get_or_add_defRPr()
 ea=OxmlElement('a:ea');ea.set('typeface',FACE);rpr.append(ea)

def translate(sh,value,num):
 p0=sh.text_frame.paragraphs[0];sz=p0.font.size.pt;bold=bool(p0.font.bold);color=str(p0.font.color.rgb)
 x,y,w,h=[v/Inches(1) for v in [sh.left,sh.top,sh.width,sh.height]]
 for _ in range(100):
  lines=wrap(value,sz,bold,w)
  if len(lines)*sz/72*1.15<=h+.015 and max(font(sz,bold).getlength(l) for l in lines)<=w*S+1:break
  sz-=.25
 else:raise ValueError(('Cannot fit',num,value))
 assert sz>=9,(num,value,sz)
 tf=sh.text_frame;tf.clear();tf.word_wrap=False;tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
 for i,line in enumerate(lines):
  p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.text=line;setfont(p,sz,bold,color)
  p.space_before=p.space_after=Pt(0);p.line_spacing=Pt(sz*1.15)
 layout.append(dict(slide=num,text=value,font_pt=sz,lines=len(lines),box=[x,y,w,h]))

assert len(prs.slides)==37 and len(notes)==37
for n,sl in enumerate(prs.slides,1):
 assert str(sl.background.fill.fore_color.rgb)=='FFFFFF'
 original_note=sl.notes_slide.notes_text_frame.text
 urls=list(dict.fromkeys(re.findall(r'https?://[^\s<>]+',original_note)))
 for sh in sl.shapes:
  if sh.shape_type in [MSO_SHAPE_TYPE.PICTURE,MSO_SHAPE_TYPE.MEDIA]:
   data=sh.image if sh.shape_type==MSO_SHAPE_TYPE.PICTURE else sh.poster_frame
   source_media.append((n,hashlib.sha256(data.blob).hexdigest()))
  if sh.has_text_frame and sh.text.strip():
   raw=sh.text;assert raw in translations,(n,raw)
   translate(sh,translations[raw],n)
 title=next(r['text'].replace('\n',' ') for r in layout if r['slide']==n and .8<r['box'][1]<.9)
 titles.append(title)
 text=notes[str(n)]+'\n\n來源與對照：\n對應最新版英文投影片第 '+str(n)+' 頁。實驗數值與圖表相同。\n'
 text+='\n'.join(urls) if urls else '原始資料檔案與實驗紀錄見本頁頁尾；完整方法來源見第 23 頁與英文版講者備註。'
 sl.notes_slide.notes_text_frame.text=text
 for p in sl.notes_slide.notes_text_frame.paragraphs:setfont(p,12,False)
 assert cjk(sl.notes_slide.notes_text_frame.text)
prs.core_properties.title='可變形物體追蹤：證據、機制與世界模型意義'
prs.core_properties.subject='繁體中文版；對應最新英文版 37 頁，附中文講者備註'
prs.core_properties.language='zh-TW'
out=DEST/'Deformable_Tracking_PhD_Progress_zh_TW.pptx';prs.save(out)

images=[]
for n,sl in enumerate(prs.slides,1):
 im=Image.new('RGB',(W,H),'white');draw=ImageDraw.Draw(im)
 for sh in sl.shapes:
  x,y,w,h=[v/Inches(1)*S for v in [sh.left,sh.top,sh.width,sh.height]]
  if sh.shape_type==MSO_SHAPE_TYPE.AUTO_SHAPE and sh.fill.type==MSO_FILL_TYPE.SOLID:draw.rectangle((round(x),round(y),round(x+w),round(y+h)),fill='#'+str(sh.fill.fore_color.rgb))
  if sh.shape_type in [MSO_SHAPE_TYPE.PICTURE,MSO_SHAPE_TYPE.MEDIA]:
   pic=sh.image if sh.shape_type==MSO_SHAPE_TYPE.PICTURE else sh.poster_frame
   im.paste(Image.open(io.BytesIO(pic.blob)).convert('RGB').resize((round(w),round(h)),Image.Resampling.LANCZOS),(round(x),round(y)))
  if sh.has_text_frame and sh.text.strip():
   yy=y
   for p in sh.text_frame.paragraphs:
    sz=p.font.size.pt;draw.text((round(x),round(yy)),p.text,font=font(sz,bool(p.font.bold)),fill='#'+str(p.font.color.rgb),anchor='lt');yy+=sz/72*1.15*S
 im.save(DEST/f'previews/slide_{n:02d}.png');images.append(im)
pdf=DEST/'Deformable_Tracking_PhD_Progress_zh_TW_Preview.pdf'
images[0].save(pdf,'PDF',save_all=True,append_images=images[1:],resolution=S)
images[22].save(DEST/'Six_Tracker_Evidence_Table_zh_TW.pdf','PDF',resolution=S)
sheet=Image.new('RGB',(1920,390*math.ceil(len(images)/3)),'#DCE4E8');draw=ImageDraw.Draw(sheet)
for i,im in enumerate(images):
 sheet.paste(im.resize((640,360)),((i%3)*640,(i//3)*390));draw.text(((i%3)*640+8,(i//3)*390+363),str(i+1),fill='black')
sheet.save(DEST/'contact_sheet.jpg',quality=90)
md=['# 可變形物體追蹤：繁體中文講者備註','','對應最新版英文版：29 頁正文＋8 頁附錄，共 37 頁。','']
page=['<!doctype html><meta charset="utf-8"><title>可變形物體追蹤：繁體中文版</title><style>body{font:18px system-ui;max-width:1280px;margin:30px auto;color:#162D3B;background:white}img{width:100%}section,details{margin:18px 0}a{color:#087F83}p{white-space:pre-line}</style><h1>可變形物體追蹤：研究進度</h1><p>與最新版英文版逐頁對應；29 頁正文＋8 頁附錄。PDF 與 HTML 為版面預覽，非原生 Office 匯出。</p><p><a href="Deformable_Tracking_PhD_Progress_zh_TW.pptx">PowerPoint</a> · <a href="Deformable_Tracking_PhD_Progress_zh_TW_Preview.pdf">PDF 預覽</a> · <a href="SPEAKER_NOTES_zh_TW.md">中文講者備註</a></p>']
for n,(sl,title) in enumerate(zip(prs.slides,titles),1):
 note=sl.notes_slide.notes_text_frame.text
 md.extend([f'## {n:02d}｜{title}','',note,''])
 page.append(f'<section><h2>{n:02d}｜{html.escape(title)}</h2><img src="previews/slide_{n:02d}.png"><details><summary>中文講者備註與來源</summary><p>{html.escape(note)}</p></details></section>')
for sc in ['C01','C05']:
 video=DEST/f'assets/{sc}_comparison_h264.mp4';video.write_bytes((SRC/f'assets/{sc}_comparison_h264.mp4').read_bytes())
 page.append(f'<video controls style="width:48%" src="assets/{video.name}"></video>')
for p in [DEST/'SPEAKER_NOTES_zh_TW.md',DOC/'SPEAKER_NOTES_zh_TW.md']:p.write_text('\n'.join(md).rstrip()+'\n')
(DEST/'index.html').write_text('\n'.join(page))
(DEST/'layout.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2)+'\n')
# Verify translated slide/notes count, media identity, white backgrounds and all page numbers.
cmap=TTFont(FONT,fontNumber=3).getBestCmap()
missing={c for r in layout for c in r['text'] if not c.isspace() and ord(c) not in cmap};assert not missing,missing
reloaded=Presentation(out);new_media=[]
for n,sl in enumerate(reloaded.slides,1):
 assert str(sl.background.fill.fore_color.rgb)=='FFFFFF'
 assert cjk(sl.notes_slide.notes_text_frame.text)
 assert [sh.text for sh in sl.shapes if sh.has_text_frame and abs(sh.left/Inches(1)-12.3)<.01 and abs(sh.top/Inches(1)-7)<.01]==[f'{n:02d}']
 assert not any(sh.has_text_frame and 'PHD PROGRESS' in sh.text.upper() for sh in sl.shapes)
 for sh in sl.shapes:
  if sh.shape_type in [MSO_SHAPE_TYPE.PICTURE,MSO_SHAPE_TYPE.MEDIA]:
   data=sh.image if sh.shape_type==MSO_SHAPE_TYPE.PICTURE else sh.poster_frame;new_media.append((n,hashlib.sha256(data.blob).hexdigest()))
assert new_media==source_media
assert sum(sh.shape_type==MSO_SHAPE_TYPE.MEDIA for sl in reloaded.slides for sh in sl.shapes)==2
with zipfile.ZipFile(source) as a,zipfile.ZipFile(out) as b:
 assert b.testzip() is None
 # Every image/video byte in the source deck is retained unchanged.
 am={p:hashlib.sha256(a.read(p)).hexdigest() for p in a.namelist() if p.startswith('ppt/media/')}
 bm={p:hashlib.sha256(b.read(p)).hexdigest() for p in b.namelist() if p.startswith('ppt/media/')}
 assert am==bm
validation=dict(slides=37,core=29,backup=8,source_english_sha256=hashlib.sha256(source.read_bytes()).hexdigest(),same_slide_order=True,tracker_overview_slide=3,detailed_comparison_slide=23,all_notes_traditional_chinese=True,media_unchanged=True,embedded_videos=2,white_backgrounds=True,corner_labels_removed=True,missing_font_glyphs=[],min_font_pt=min(r['font_pt'] for r in layout),native_office_render=False,chart_labels='Original chart labels and method/metric identifiers retained; Chinese explanations in slide text and notes.',artifacts={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in [out,pdf,DEST/'SPEAKER_NOTES_zh_TW.md',DEST/'Six_Tracker_Evidence_Table_zh_TW.pdf']})
(DOC/'validation.json').write_text(json.dumps(validation,ensure_ascii=False,indent=2)+'\n');print(json.dumps(validation,ensure_ascii=False,indent=2))
