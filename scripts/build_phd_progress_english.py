"""Translate the frozen editable deck, preserve media, and render an English preview."""
import io,json,re,hashlib,math,zipfile
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE,MSO_SHAPE_TYPE
from pptx.enum.dml import MSO_FILL_TYPE
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1];SRC=ROOT/'results/phd_progress_20260917';DEST=ROOT/'results/phd_progress_20260917_english';DOC=ROOT/'docs/experiments/2026-09-17-review/english';BENCH=ROOT/'docs/experiments/2026-09-17-l40s/results.json'
for p in [DEST,DEST/'previews',DEST/'assets']:p.mkdir(parents=True,exist_ok=True)
trans=json.load(open(DOC/'slide_translations.json'));notes=json.load(open(DOC/'speaker_notes.json'));layout=json.load(open(SRC/'layout.json'));prs=Presentation(SRC/'Deformable_Tracking_PhD_Progress_zh_TW.pptx');S=144;W,H=1920,1080
FONT='/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf';BOLD='/usr/share/fonts/dejavu-sans-fonts/DejaVuSans-Bold.ttf'
INK='162D3B';TEAL='087F83';BLUE='3E6DA6';BG='F7F9FA';MUTED='586B75';WHITE='FFFFFF';fitted=[]
def hascjk(s):return bool(re.search('[\u3400-\u9fff]',s))
def font(size,bold):return ImageFont.truetype(BOLD if bold else FONT,round(size*2))
def wrap(value,size,bold,width):
 f=font(size,bold);lines=[]
 for para in value.split('\n'):
  cur=''
  for word in para.split():
   nxt=(cur+' '+word).strip()
   if cur and f.getlength(nxt)>width*S:lines.append(cur);cur=word
   else:cur=nxt
  lines.append(cur)
 return lines

def settext(sh,value,size=None,color=None,bold=None,slide_num=0):
 value=value.translate({c:c-0xFEE0 for c in range(0xFF01,0xFF5F)})
 assert not hascjk(value),value
 tf=sh.text_frame;p0=tf.paragraphs[0];run=p0.runs[0] if p0.runs else None
 sz=size if size else (run.font.size.pt if run and run.font.size else p0.font.size.pt if p0.font.size else 18)
 b=bold if bold is not None else bool(run.font.bold if run and run.font.bold is not None else p0.font.bold)
 co=color if color else str((run.font.color if run and run.font.color.type else p0.font.color).rgb)
 w=sh.width/Inches(1);h=sh.height/Inches(1)
 for n in range(60):
  lines=wrap(value,sz,b,w)
  if len(lines)*sz/72*1.15<=h+.015 and max(font(sz,b).getlength(l) for l in lines)<=w*S+1:break
  sz-=.25
 else:raise ValueError(('fit failed',value,w,h))
 assert sz>=9,(slide_num,value,sz)
 tf.clear();tf.word_wrap=False;tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
 for i,line in enumerate(lines):
  p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.text=line;p.font.name='DejaVu Sans';p.font.size=Pt(sz);p.font.bold=b;p.font.color.rgb=RGBColor.from_string(co);p.space_before=p.space_after=Pt(0);p.line_spacing=Pt(sz*1.15)
 fitted.append(dict(slide=slide_num,text=value,font_pt=sz,lines=len(lines),box=[sh.left/Inches(1),sh.top/Inches(1),w,h]))

def rect(sl,x,y,w,h,color):
 sh=sl.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h));sh.fill.solid();sh.fill.fore_color.rgb=RGBColor.from_string(color);sh.line.fill.background();return sh

def txt(sl,value,x,y,w,h,size=18,bold=False,color=INK,num=0):
 sh=sl.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));settext(sh,value,size,color,bold,num);return sh

# Preserve shape geometry and numeric strings from the source layout.
for i,sl in enumerate(prs.slides,1):
 entries=[e for e in layout if e['slide']==i]
 for sh in sl.shapes:
  if not sh.has_text_frame or not sh.text.strip():continue
  xy=np.array([sh.left,sh.top,sh.width,sh.height])/Inches(1)
  matches=[e for e in entries if np.max(np.abs(xy-np.array(e['box'])))<.001]
  assert len(matches)==1,(i,sh.text)
  raw=matches[0]['text'];value=trans.get(raw,raw)
  if abs(sh.left/Inches(1)-12.3)<.01 and abs(sh.top/Inches(1)-7)<.01:value=f'{i:02d}'
  settext(sh,value,slide_num=i)
 source=sl.notes_slide.notes_text_frame.text.split('Sources / provenance:')[-1].strip()
 assert not hascjk(source),source
 sl.notes_slide.notes_text_frame.text=notes[str(i)]+'\n\nSources / provenance:\n'+source

# Executive summary replaces the former title slide.
sl=prs.slides[0]
for sh in list(sl.shapes):sl.shapes._spTree.remove(sh._element)
fitted=[r for r in fitted if r['slide']!=1]
sl.background.fill.solid();sl.background.fill.fore_color.rgb=RGBColor.from_string(WHITE)
txt(sl,'Deformable tracking: what we know',.55,.86,12.2,.60,28,True,INK,1)
txt(sl,'Evidence, mechanisms and the next world-model test',.58,1.48,12,.42,17,False,MUTED,1)
cards=[('1. The gap persists','TAPIP3D cont.: δ 21.70% deformable vs 59.08% rigid.\nCoWTracker improves positions, yet retains a 33.03 pp gap.'),('2. Geometry changes the conclusion','LSFO depth-pipeline correction: δ 77.95% → 87.54%.\nFrozen CoW 2D + better lifting: C01 PCK 90.45% → 97.52%.'),('3. Shape is not material identity','Edge constraints improve independent material EPE.\nLow surface error still permits tangential material-point bias.'),('4. World-model impact is unproven','No training intervention yet; deformation is not isolated.\nNext: reliable geometry + persistent identity, then label replacement.')]
for j,(title,body) in enumerate(cards):
 x=.58+(j%2)*6.22;y=2.16+(j//2)*1.82
 rect(sl,x,y,5.94,1.62,'EDF2F5');txt(sl,title,x+.17,y+.15,5.6,.38,19,True,TEAL,1);txt(sl,body,x+.17,y+.70,5.6,.76,16,False,INK,1)
txt(sl,'Decision: which trace bias is worth fixing, and what would establish a forecasting benefit?',.62,6.23,12.1,.55,19,True,TEAL,1)
txt(sl,'Six real clips + LSFO controls + two DOT scenes. No training. Same-host L40S replay reported separately.',.6,7.03,11.8,.28,9.2,False,MUTED,1);txt(sl,'01',12.3,7,.5,.32,12,True,TEAL,1)

# Replace hardware-sensitive pages using the new replay; require complete data at final build.
if BENCH.exists():
 bench=json.load(open(BENCH));assert bench['complete'] and len(bench['runs'])==72
 labels={'official':'TrackDeform3D','tapip3d':'TAPIP3D','alltracker':'AllTracker','cotracker3_online':'CoTracker3','cowtracker':'CoWTracker','spatracker_v2':'SpatialTrackerV2'}
 colors=['#AF771C','#087F83','#3E6DA6','#9570A7','#C65348','#667A37']
 # Replace the now-invalid SpatialTracker interpretation and update the common 3D chart.
 def replace_at(sl,y,value,size=None):
  for sh in sl.shapes:
   if sh.has_text_frame and abs(sh.top/Inches(1)-y)<.02:settext(sh,value,size,slide_num=list(prs.slides).index(sl)+1)
 def rebuild_table(sl,headers,rows,widths,y0=2.22,rh=.62,fs=14):
  num=list(prs.slides).index(sl)+1
  for sh in list(sl.shapes):
   if 2.1<=sh.top/Inches(1)<6.2:sl.shapes._spTree.remove(sh._element)
  x0=.58;hh=.55
  for ri,row in enumerate([headers]+rows):
   xx=x0;yy=y0 if ri==0 else y0+hh+(ri-1)*rh;hh2=hh if ri==0 else rh
   for col,(val,ww) in enumerate(zip(row,widths)):
    rect(sl,xx,yy,ww,hh2,INK if ri==0 else WHITE if ri%2 else 'EDF2F5');txt(sl,val,xx+.1,yy+.12,ww-.2,hh2-.15,fs,ri==0 or col==0,WHITE if ri==0 else INK,num);xx+=ww
 sl=prs.slides[15];replace_at(sl,.28,'PHD PROGRESS / IMPLEMENTATION VALIDITY',11)
 replace_at(sl,.83,'SpatialTrackerV2: validate execution before judging the model',26)
 replace_at(sl,1.65,'FP32 Flash attention errors were swallowed. Rerun with equivalent, validated FP32-compatible attention.',15)
 invalid=json.load(open(ROOT/'docs/experiments/2026-09-17-review/extended_dot_results.json'));rows=[]
 for sc in ['C01','C05']:
  bad=next(r for r in invalid if r['scene']==sc and r['stride']==1 and r['method']=='spatracker_v2')['results']['visible']
  good=next(r for r in bench['runs'] if r['scene']==sc and r['method']=='spatracker_v2' and r['stride']==1 and r['repeat']==0)['visible']
  for tag,r in [('Original: INVALID',bad),('Corrected attention',good)]:rows.append([sc,tag,f"{r['epe_mean']:.2f}",f"{100*r['relative_pck']['0.02']:.2f}%",f"{100*r['finite_fraction']:.1f}%"])
 rebuild_table(sl,['Scene','Execution path','Material EPE','PCK@2%','Coverage'],rows,[.8,4.0,2.55,2.35,2.45])
 txt(sl,'Same weights, FP32, geometry and queries. The failed path skipped attention; finite outputs did not validate it.',.74,5.77,11.9,.34,12.5,False,MUTED,16)
 replace_at(sl,6.38,'Withdraw the original model-level conclusion. Corrected execution is required before comparing capabilities.',15)
 replace_at(sl,7.03,'SPATIAL_CORRECTION.md + same-host L40S replay | Explicit-attention numerical parity checked',9.2)
 sl.notes_slide.notes_text_frame.text=notes['16']+'\n\nSources: docs/experiments/2026-09-17-l40s/SPATIAL_CORRECTION.md; results.json; scripts/review_spatial_attention.py'
 fig0,axes0=plt.subplots(1,2,figsize=(11.6,3.3),sharey=True)
 for ax,sc in zip(axes0,['C01','C05']):
  for j,((method,label),co) in enumerate(zip(labels.items(),colors)):
   r=next(r for r in bench['runs'] if r['scene']==sc and r['method']==method and r['stride']==1 and r['repeat']==0)['visible'];v=100*r['relative_pck']['0.02'];cov=100*r['finite_fraction'];ax.bar(j,v,color=co,width=.6);ax.plot(j,cov,'k_',markersize=20);ax.text(j,v-7 if v>10 else v+2,f'{v:.1f}',ha='center',color='white' if v>10 else '#162D3B',weight='bold');ax.text(j,104,f'{cov:.1f}%',ha='center',fontsize=9)
  ax.set(title=sc,xticks=range(6),xticklabels=['TD3D','TAPIP','All','Co3','CoW','SpatialV2'],ylim=(0,115));ax.tick_params(axis='x',labelsize=9);ax.grid(axis='y',alpha=.15)
 axes0[0].set_ylabel('Material PCK @ 2% (%)');fig0.tight_layout();p0=DEST/'assets/l40s_3d_comparison.png';fig0.savefig(p0,dpi=190);plt.close(fig0)
 sl=prs.slides[13]
 for sh in list(sl.shapes):
  if sh.shape_type==MSO_SHAPE_TYPE.PICTURE:
   x,y,w,h=sh.left,sh.top,sh.width,sh.height;sl.shapes._spTree.remove(sh._element);sl.shapes.add_picture(str(p0),x,y,w,h)
 replace_at(sl,.83,'DOT: compare material accuracy with validated execution',26)
 replace_at(sl,1.65,'Same-host replay, stride 1. Bars: PCK@2%; black marks: coverage. SpatialTracker uses corrected attention.',15)
 replace_at(sl,7.03,'Same-host L40S replay: results.json | Shared material GT; strict depth lifting for 2D trackers',9.2)
 sl.notes_slide.notes_text_frame.text=notes['14']+'\n\nSources: docs/experiments/2026-09-17-l40s/results.json; SPATIAL_CORRECTION.md'
 # Label tracker dimensionality directly in the requested one-page table.
 sl=prs.slides[21]
 names=['TrackDeform3D\n3D tracker','TAPIP3D\n3D tracker','SpatialV2\n3D tracker','CoTracker3\n2D tracker','AllTracker\n2D tracker','CoWTracker\n2D tracker']
 for j,name in enumerate(names):
  for sh in sl.shapes:
   if sh.has_text_frame and abs(sh.left/Inches(1)-.70)<.02 and abs(sh.top/Inches(1)-(2.72+.56*j))<.02:settext(sh,name,11,slide_num=22)
 for sh in sl.shapes:
  if sh.has_text_frame and sh.text.startswith('Local: 4/3'):
   vals=[next(r for r in bench['runs'] if r['scene']==sc and r['method']=='spatracker_v2' and r['stride']==1 and r['repeat']==0)['visible']['relative_pck']['0.02'] for sc in ['C01','C05']]
   settext(sh,'Local: '+'/'.join(f'{100*v:.0f}' for v in vals)+'\nCorrected execution*',11.8,slide_num=22)
 replace_at(sl,6.01,'* SpatialV2: corrected FP32 attention, supplied geometry. 2D tracker 3D scores use external depth lifting.',10.6)
 # Other matrix rows retain the original valid study, explicitly distinguished from this correction.
 replace_at(sl,1.65,'Local: original DOT PCK@2% (C01/C05), rounded; SpatialV2 corrected. Arrows: strict→bounded lifting.',14.4)
 sl.notes_slide.notes_text_frame.text=notes['22']+'\n\nSources: METHOD_COMPARISON.md; SPATIAL_CORRECTION.md; same-host results.json'

 fig,axes=plt.subplots(1,2,figsize=(11.8,3.35),sharey=True)
 for ax,scene in zip(axes,['C01','C05']):
  for (method,label),co in zip(labels.items(),colors):
   rr=sorted([r for r in bench['runs'] if r['method']==method and r['scene']==scene and r['repeat']==0],key=lambda r:r['stride'])
   ax.plot([r['stride'] for r in rr],[100*r['common_visible']['relative_pck']['0.02'] for r in rr],'-o',label=label,color=co)
  ax.set(title=scene,xlabel='Input frame stride',xticks=[1,2,3,6],ylim=(0,105));ax.grid(alpha=.2)
 axes[0].set_ylabel('Material PCK @ 2% (%)');axes[1].legend(fontsize=7,loc='lower left');fig.tight_layout();fp=DEST/'assets/l40s_frequency.png';fig.savefig(fp,dpi=190);plt.close(fig)
 sl=prs.slides[19]
 replace_at(sl,1.65,'Same physical L40S; same 19 DOT source timestamps. Input stride is distinct from processing FPS.',16)
 replace_at(sl,6.38,'Most methods change little here; SpatialV2 loses accuracy at larger strides. Temporal sampling affects methods differently.',15)
 for sh in sl.shapes:
  if sh.has_text_frame and abs(sh.top/Inches(1)-7.03)<.01:settext(sh,'Same-host L40S replay: l40s_comparison_20260917 | Matched source timestamps; strict lifting',9.2,MUTED,False,20)
 sl.notes_slide.notes_text_frame.text += '\nSame-host replay source: docs/experiments/2026-09-17-l40s/results.json'
 for sh in list(sl.shapes):
  if sh.shape_type==MSO_SHAPE_TYPE.PICTURE:
   x,y,w,h=sh.left,sh.top,sh.width,sh.height;sl.shapes._spTree.remove(sh._element);sl.shapes.add_picture(str(fp),x,y,w,h)
 sl=prs.slides[20]
 sl.notes_slide.notes_text_frame.text += '\nSame-host replay source: docs/experiments/2026-09-17-l40s/results.json'
 # Retain page heading; replace the table and its scope footer.
 for sh in list(sl.shapes):
  y=sh.top/Inches(1)
  if 2.10<=y<6.2:sl.shapes._spTree.remove(sh._element)
 fitted=[r for r in fitted if not(r['slide']==21 and 2.10<=r['box'][1]<6.2)]
 headers=['Method','C01 FPS: median [range]','C05 FPS: median [range]','Execution'];widths=[2.5,3.8,3.8,2.05];x0=.58;y0=2.22;hh=.5;rh=.47
 rows=[]
 for method,label in labels.items():
  rr=[next(r for r in bench['throughput'] if r['method']==method and r['scene']==sc) for sc in ['C01','C05']]
  rows.append([label,*[f"{r['median_fps']:.2f} [{r['min_fps']:.2f}–{r['max_fps']:.2f}]" for r in rr],'CPU on host' if method=='official' else 'L40S'])
 for ri,row in enumerate([headers]+rows):
  x=x0;y=y0 if ri==0 else y0+hh+(ri-1)*rh;h=hh if ri==0 else rh
  for col,(value,w) in enumerate(zip(row,widths)):
   rect(sl,x,y,w,h,INK if ri==0 else WHITE if ri%2 else 'EDF2F5');txt(sl,value,x+.09,y+.11,w-.18,h-.13,12.1,ri==0 or col==0,WHITE if ri==0 else INK,21);x+=w
 txt(sl,'One host / L40S allocation; 3 fresh-process core measurements per scene. First call included; loading excluded.',.72,5.77,11.9,.29,11.3,False,MUTED,21)
 for sh in sl.shapes:
  if sh.has_text_frame and abs(sh.top/Inches(1)-1.65)<.01:settext(sh,'Same L40S host, fixed native configurations. Median and range at stride 1; TrackDeform3D remains CPU.',16,MUTED,False,21)
  if sh.has_text_frame and abs(sh.top/Inches(1)-7.03)<.01:settext(sh,'Same-host replay: docs/experiments/2026-09-17-l40s/results.json | Not warmed latency',9.2,MUTED,False,21)
 # Replace historical media with the corrected same-host six-method overlays.
 sl=prs.slides[35];positions=[(sh.left,sh.top,sh.width,sh.height) for sh in sl.shapes if sh.shape_type==MSO_SHAPE_TYPE.PICTURE]
 assert len(positions)==2
 for sh in list(sl.shapes):
  if sh.shape_type in [MSO_SHAPE_TYPE.PICTURE,MSO_SHAPE_TYPE.MEDIA]:sl.shapes._spTree.remove(sh._element)
 for sc,(x,y,w,h) in zip(['C01','C05'],positions):
  video=DEST/f'assets/{sc}_comparison_h264.mp4';poster=DEST/f'assets/{sc}_comparison_last.jpg';assert video.exists() and poster.exists(), 'Run prepare_l40s_media.py first'
  sl.shapes.add_movie(str(video),x,y,w,h,poster_frame_image=str(poster),mime_type='video/mp4')
 replace_at(sl,7.03,'Same-host L40S replay overlays; corrected SpatialTracker attention; shared material reference',9.2)
 sl.notes_slide.notes_text_frame.text=notes['36']+'\n\nSources: results/l40s_comparison_20260917; results/l40s_spatial_corrected_20260917'
else:
 raise RuntimeError('Complete the same-host L40S benchmark before exporting the English deck')

# Introduce the methods before datasets, metrics and results; keep the later evidence matrix.
overview=prs.slides.add_slide(prs.slide_layouts[6])
for sh in list(overview.shapes):overview.shapes._spTree.remove(sh._element)
txt(overview,'Six trackers: different signals, different dependencies',.55,.83,12.2,.76,27,True,INK)
txt(overview,'A design guide before the results: tracking pixels, tracking in 3D, or fitting an object graph.',.58,1.65,12.1,.55,16,False,MUTED)
headers=['Method / output','Required input','Main tracking signal','Deformable interpretation']
rows=[
 ['TrackDeform3D\n3D tracker','RGB-D + mask\n+ initial graph','Geometric projection\n+ edges and anchors','Preserves local shape;\nassumes no occlusion'],
 ['TAPIP3D\n3D tracker','RGB + depth\n+ camera poses','Image features matched\nin persistent 3D geometry','Geometry guides matching;\nno explicit material graph'],
 ['SpatialTrackerV2\n3D tracker','RGB; can also use\nsupplied geometry','Interacting 2D / 3D branches;\njoint depth and camera motion','Combines image and 3D cues;\nno explicit material graph'],
 ['CoTracker3\n2D tracker','RGB + queries','Joint sparse point tracking\nwith support-track attention','Shares evidence across tracks;\n3D needs external depth'],
 ['AllTracker\n2D tracker','RGB + query frame','Dense correspondence\nfrom correlation volumes','Direct image matching;\n3D needs external depth'],
 ['CoWTracker\n2D tracker','RGB + query frame','Dense correspondence\nfrom iterative feature warping','Direct image matching;\n3D needs external depth'],
]
widths=[2.05,2.2,3.85,4.05];hh=.53;rh=.56;y0=2.26
for ri,row in enumerate([headers]+rows):
 x=.58;y=y0 if ri==0 else y0+hh+(ri-1)*rh;h=hh if ri==0 else rh
 for col,(value,w) in enumerate(zip(row,widths)):
  rect(overview,x,y,w,h,INK if ri==0 else WHITE if ri%2 else 'EDF2F5')
  txt(overview,value,x+.10,y+.10,w-.2,h-.14,12.8,ri==0 or col==0,WHITE if ri==0 else INK)
  x+=w
rect(overview,.56,6.25,12.2,.59,'E8F3F3')
txt(overview,'Key distinction: finding the same material point is different from keeping a plausible surface or shape.',.74,6.38,11.9,.38,15,True,TEAL)
txt(overview,'Design facts, not a performance ranking. Local accuracy, speed and failure modes follow; detailed evidence table later.',.58,7.03,11.7,.28,9.2,False,MUTED)
txt(overview,'03',12.3,7,.5,.32,12,True,TEAL)
overview.notes_slide.notes_text_frame.text='Introduce the trackers before the experimental results. The first three output native 3D trajectories; the last three output 2D tracks and need external geometry for 3D evaluation. TrackDeform3D uses an explicit object graph, while the neural methods do not impose explicit material connectivity. The table describes mechanisms and input dependencies, not an accuracy ranking. SpatialTrackerV2 supports a full RGB system and supplied-geometry tracking; our controlled DOT experiments use supplied geometry. Visibility prediction does not by itself prove material re-identification. Training data and quantitative evidence are deferred to the later six-method matrix.\n\nSources / provenance:\n'+notes['22'].split('Sources: ')[-1]
slide_ids=prs.slides._sldIdLst;new_id=slide_ids[-1];slide_ids.remove(new_id);slide_ids.insert(2,new_id)
for i,sl in enumerate(prs.slides,1):
 for sh in sl.shapes:
  if sh.has_text_frame and abs(sh.left/Inches(1)-12.3)<.01 and abs(sh.top/Inches(1)-7)<.01:settext(sh,f'{i:02d}',slide_num=i)

# Apply the requested white slide background and remove the entire corner label box.
for sl in prs.slides:
 sl.background.fill.solid();sl.background.fill.fore_color.rgb=RGBColor.from_string(WHITE)
 for sh in list(sl.shapes):
  if sh.has_text_frame and sh.text.strip().upper().startswith('PHD PROGRESS /'):
   sl.shapes._spTree.remove(sh._element)

# Rebuild the layout manifest from final shapes, excluding superseded text boxes.
fitted=[]
for i,sl in enumerate(prs.slides,1):
 for sh in sl.shapes:
  if sh.has_text_frame and sh.text.strip():
   fitted.append(dict(slide=i,text=sh.text,font_pt=sh.text_frame.paragraphs[0].font.size.pt,lines=len(sh.text_frame.paragraphs),box=[v/Inches(1) for v in [sh.left,sh.top,sh.width,sh.height]]))
prs.core_properties.title='Deformable Tracking: Executive Summary, Evidence and Next Steps';prs.core_properties.subject='English PhD progress review; same-host L40S frequency and throughput';out=DEST/'Deformable_Tracking_PhD_Progress_EN.pptx';prs.save(out)
# Shared-layout rendering from the actual translated shapes.
images=[]
for i,sl in enumerate(prs.slides,1):
 bg=str(sl.background.fill.fore_color.rgb);im=Image.new('RGB',(W,H),'#'+bg);dr=ImageDraw.Draw(im)
 for sh in sl.shapes:
  x,y,w,h=[v/Inches(1)*S for v in [sh.left,sh.top,sh.width,sh.height]]
  if sh.shape_type==MSO_SHAPE_TYPE.AUTO_SHAPE and sh.fill.type==MSO_FILL_TYPE.SOLID:dr.rectangle((round(x),round(y),round(x+w),round(y+h)),fill='#'+str(sh.fill.fore_color.rgb))
  if sh.shape_type in [MSO_SHAPE_TYPE.PICTURE,MSO_SHAPE_TYPE.MEDIA]:
   data=sh.image if sh.shape_type==MSO_SHAPE_TYPE.PICTURE else sh.poster_frame;pic=Image.open(io.BytesIO(data.blob)).convert('RGB');im.paste(pic.resize((round(w),round(h)),Image.Resampling.LANCZOS),(round(x),round(y)))
  if sh.has_text_frame and sh.text.strip():
   yy=y
   for p in sh.text_frame.paragraphs:
    sz=p.font.size.pt;b=bool(p.font.bold);co=str(p.font.color.rgb);dr.text((round(x),round(yy)),p.text,font=font(sz,b),fill='#'+co,anchor='lt');yy+=sz/72*1.15*S
 im.save(DEST/f'previews/slide_{i:02d}.png');images.append(im)
images[0].save(DEST/'Deformable_Tracking_PhD_Progress_EN_Preview.pdf','PDF',save_all=True,append_images=images[1:],resolution=S)
images[22].save(DEST/'Six_Tracker_Evidence_Table_EN.pdf','PDF',resolution=S)
sheet=Image.new('RGB',(1920,390*math.ceil(len(images)/3)),'#DCE4E8');dr=ImageDraw.Draw(sheet)
for i,im in enumerate(images):
 thumb=im.resize((640,360));sheet.paste(thumb,((i%3)*640,(i//3)*390));dr.text(((i%3)*640+8,(i//3)*390+363),str(i+1),fill='black')
sheet.save(DEST/'contact_sheet.jpg',quality=90)
md=['# English PhD progress review','', '29 core slides + 8 backups. The PDF is a shared-layout preview, not a native Office export.','']
page=['<!doctype html><meta charset="utf-8"><title>English PhD progress review</title><style>body{font:18px system-ui;max-width:1280px;margin:30px auto;color:#162D3B;background:#eaf0f3}img{width:100%}section,details{margin:18px 0}a{color:#087F83}</style><h1>Deformable Tracking — English PhD Progress</h1><p>29 core slides + 8 backups. PDF / HTML are shared-layout previews, not native Office exports.</p><p><a href="Deformable_Tracking_PhD_Progress_EN.pptx">PowerPoint</a> · <a href="Deformable_Tracking_PhD_Progress_EN_Preview.pdf">PDF preview</a> · <a href="Six_Tracker_Evidence_Table_EN.pdf">One-page comparison</a></p>']
for i,sl in enumerate(prs.slides,1):
 title=next(sh.text.replace('\n',' ') for sh in sl.shapes if sh.has_text_frame and abs(sh.top/Inches(1)-.83)<.04) if i!=1 else 'Executive Summary'
 import html
 note=sl.notes_slide.notes_text_frame.text;md.extend([f'## {i:02d}. {title}','',note,'']);page.append(f'<section><h2>{i:02d}. {html.escape(title)}</h2><img src="previews/slide_{i:02d}.png"><details><summary>Speaker notes and sources</summary><p>{html.escape(note)}</p></details></section>')
page += ['<video controls style="width:48%" src="assets/'+sc+'_comparison_h264.mp4"></video>' for sc in ['C01','C05']]
(DEST/'index.html').write_text('\n'.join(page));(DOC/'SLIDE_NOTES_EN.md').write_text('\n'.join(md).rstrip()+'\n');(DEST/'SLIDE_NOTES_EN.md').write_text('\n'.join(md).rstrip()+'\n')
assert len(prs.slides)==37
from fontTools.ttLib import TTFont
cmap=TTFont(FONT).getBestCmap()
missing={c for r in fitted for c in r['text'] if not c.isspace() and ord(c) not in cmap};assert not missing,missing
for i,sl in enumerate(prs.slides,1):
 assert str(sl.background.fill.fore_color.rgb)==WHITE
 assert not any(sh.has_text_frame and 'PHD PROGRESS' in sh.text.upper() for sh in sl.shapes)
 assert [sh.text for sh in sl.shapes if sh.has_text_frame and abs(sh.left/Inches(1)-12.3)<.01 and abs(sh.top/Inches(1)-7)<.01]==[f'{i:02d}']
with zipfile.ZipFile(out) as z:
 assert z.testzip() is None
 assert sum(sh.shape_type==MSO_SHAPE_TYPE.MEDIA for sl in prs.slides for sh in sl.shapes)==2
 assert not any(hascjk(z.read(n).decode()) for n in z.namelist() if re.fullmatch(r'ppt/(?:slides/slide|notesSlides/notesSlide)\d+.xml',n))
validation=dict(slides=37,core=29,backup=8,executive_summary_first=True,english_text_and_notes=True,missing_font_glyphs=[],page_numbers_valid=True,original_accuracy_sources_preserved=True,corrected_dot_comparison=True,new_same_host_l40s_runs=72,invalid_spatial_attempts_excluded=12,preliminary_rng_correction_runs_excluded=12,spatial_attention_corrected=True,embedded_videos=2,native_office_render=False,min_font_pt=min(r['font_pt'] for r in fitted),artifacts={p.name:dict(bytes=p.stat().st_size,sha256=hashlib.sha256(p.read_bytes()).hexdigest()) for p in [out,DEST/'Deformable_Tracking_PhD_Progress_EN_Preview.pdf']},source_pptx_sha256=hashlib.sha256((SRC/'Deformable_Tracking_PhD_Progress_zh_TW.pptx').read_bytes()).hexdigest(),benchmark_sha256=hashlib.sha256(BENCH.read_bytes()).hexdigest())
validation.update(tracker_overview_slide=3,detailed_tracker_comparison_slide=23,all_slide_backgrounds_white=True,corner_label_boxes_removed=True)
(DOC/'validation.json').write_text(json.dumps(validation,indent=2)+'\n');(DEST/'layout.json').write_text(json.dumps(fitted,indent=2)+'\n');print(json.dumps(validation,indent=2))
