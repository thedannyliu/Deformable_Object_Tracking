"""Minimal English weekly deck from frozen completed evidence; no inference/GT edits.

PPTX text/tables/diagrams are editable. PDF/Pillow previews share the layout spec
and are not native Office renders. New overlays read immutable prediction arrays.
"""
from pathlib import Path
import csv, hashlib, html, json, math, shutil, subprocess, zipfile
import av
import cv2
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_CONNECTOR
from pptx.enum.text import PP_ALIGN
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import build_tracking_presentation as h

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'results/weekly_progress_20261027_v1'
DOC=ROOT/'docs/presentations/weekly_20261027'
ASSETS=OUT/'assets';PREV=OUT/'previews'
WM=ROOT/'docs/experiments/2026-10-27-world-memory'
INK='16212D';MUTED='64717D';ACCENT='127F91';LINE='DDE3E7';WHITE='FFFFFF';PALE='F4F7F8';ORANGE='B75A31'
CLIPS=['aloha_high_ep000_5to10','youtube_cloth','youtube_wipe_table','rigid_yellow_block','rigid_patterned_tray','rigid_rubiks_cube']
LABELS=['Paper','Shirt','Wipe','Block','Tray','Cube']
SHOW=[CLIPS[0],CLIPS[1],CLIPS[4]]
MODELS=['chat_gpt6_high','taptrv3','trackonr','tapnextpp','bootstapir']
NAMES={'chat_gpt6_high':'Chat UI GPT 6 high','taptrv3':'TAPTRv3 R18','trackonr':'Track-On-R','tapnextpp':'TAPNext++','bootstapir':'BootsTAPIR'}
ACCESS={'chat_gpt6_high':'Sparse batches, up to 6 targets; batch lookahead','taptrv3':'All frames; causal streaming','trackonr':'All frames; causal recurrence','tapnextpp':'All frames; causal recurrence','bootstapir':'All frames; offline future access'}
SOURCES={};SLIDES=[];MOVIES=[];MEDIA={};INPUT_CACHE={};CONTRACTS={};QUERY_DELTAS={}

def sha(path):
 path=Path(path);digest=hashlib.sha256()
 with path.open('rb') as stream:
  for chunk in iter(lambda:stream.read(8*1024*1024),b''):digest.update(chunk)
 return digest.hexdigest()

def source(path):
 path=Path(path);key=str(path.relative_to(ROOT));value=sha(path)
 if key in SOURCES:assert SOURCES[key]==value
 SOURCES[key]=value;return path

def read(path):return json.loads(source(path).read_text())
def write(path,value):Path(path).write_text(json.dumps(value,indent=2,ensure_ascii=False,allow_nan=False)+'\n')
def text(*args,**kwargs):return h.txt(*args,**kwargs)

def new(title,subtitle='',section='WEEKLY PROGRESS',blank=False):
 h.slide=h.prs.slides.add_slide(h.prs.slide_layouts[6]);h.canvas=Image.new('RGB',(round(h.SW*h.S),round(h.SH*h.S)),'white');h.draw=ImageDraw.Draw(h.canvas)
 h.slides.append(h.canvas);h.all_text.append([])
 h.slide.background.fill.solid();h.slide.background.fill.fore_color.rgb=RGBColor.from_string(WHITE)
 if not blank:text(section,.58,.23,12,.22,size=10,color=ACCENT,bold=True)
 text(title,.58,.64,12.18,.78,size=32,color=INK,bold=True)
 h.box(.6,1.45,12.1,.015,LINE)
 if subtitle:text(subtitle,.6,1.58,12.08,.58,size=16,color=MUTED)
 text('27 OCT 2026  |  MATERIAL-POINT TRACKING',.6,7.15,11,.2,size=9.5,color=MUTED)
 text(f'{len(h.slides):02d}',12.25,7.12,.5,.25,size=11,color=MUTED)
 SLIDES.append(dict(title=title,subtitle=subtitle,section=section,blank=blank,notes='',sources=[]))
 print('SLIDE',len(SLIDES),title,flush=True)

def notes(body,*paths):
 evidence=[str(source(p).relative_to(ROOT)) for p in paths]
 SLIDES[-1].update(notes=body,sources=evidence)
 h.note(body+'\n\nEvidence:\n'+'\n'.join(evidence))

def small(body,y=6.75,color=MUTED):text(body,.65,y,12,.32,size=12,color=color)

def table(headers,rows,widths,y=2.15,row_h=.36,size=16):
 x=.6;total=sum(widths);shape=h.slide.shapes.add_table(len(rows)+1,len(headers),Inches(x),Inches(y),Inches(total),Inches(row_h*(len(rows)+1)));tab=shape.table
 for i,w in enumerate(widths):tab.columns[i].width=Inches(w)
 for r,values in enumerate([headers]+rows):
  xx=x
  for c,(value,w) in enumerate(zip(values,widths)):
   cell=tab.cell(r,c);cell.margin_left=Inches(.07);cell.margin_right=Inches(.05);cell.margin_top=Inches(.045);cell.margin_bottom=0
   cell.fill.solid();cell.fill.fore_color.rgb=RGBColor.from_string(WHITE)
   cell.text=str(value);paragraph=cell.text_frame.paragraphs[0];paragraph.alignment=PP_ALIGN.LEFT if c==0 else PP_ALIGN.CENTER
   paragraph.font.name='Arial';paragraph.font.size=Pt(size);paragraph.font.bold=(r==0 or c==len(headers)-1);paragraph.font.color.rgb=RGBColor.from_string(INK if r==0 or c==0 else MUTED)
   paragraph.space_after=Pt(0);paragraph.space_before=Pt(0)
   font=ImageFont.truetype(h.BOLD if r==0 or c==len(headers)-1 else h.FONT,round(size*h.S/72))
   label=str(value);width=h.draw.textlength(label,font=font)
   assert width<(w-.08)*h.S+3,(SLIDES[-1]['title'],label,w,width/h.S)
   yy=y+r*row_h;px=xx+.07 if c==0 else xx+(w-width/h.S)/2
   h.draw.text((round(px*h.S),round((yy+.065)*h.S)),label,font=font,fill=h.rgb(INK if r==0 or c==0 else MUTED),anchor='lt')
   h.draw.line((round(xx*h.S),round((yy+row_h)*h.S),round((xx+w)*h.S),round((yy+row_h)*h.S)),fill=h.rgb(LINE),width=1)
   xx+=w
 h.all_text[-1].append(' | '.join(headers));h.all_text[-1].extend(' | '.join(map(str,r)) for r in rows)
 return shape

def node(label,x,y,w=2.0,hgt=.74,accent=False):
 h.box(x,y,w,hgt,PALE,line=LINE);text(label,x+.12,y+.14,w-.24,hgt-.19,size=19,color=ACCENT if accent else INK,bold=True)

def arrow(x1,y1,x2,y2):
 c=h.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(x1),Inches(y1),Inches(x2),Inches(y2));c.line.color.rgb=RGBColor.from_string(ACCENT);c.line.width=Pt(1.6)
 h.draw.line((round(x1*h.S),round(y1*h.S),round(x2*h.S),round(y2*h.S)),fill=h.rgb(ACCENT),width=3)
 text('>',x2-.08,y2-.13,.22,.28,size=17,color=ACCENT)

def bullets(items,x=.7,y=2.45,w=11.8,size=24,gap=1.05):
 for i,item in enumerate(items):text(item,x,y+i*gap,w,.9,size=size,color=INK)

def video_asset(path,slug,caption):
 path=source(path);target=ASSETS/(slug+'.mp4');poster=ASSETS/(slug+'.jpg')
 if not target.exists():shutil.copyfile(path,target)
 assert sha(target)==sha(path)
 with av.open(str(target)) as c:
  stream=c.streams.video[0];frames=list(c.decode(video=0));assert len(frames)>0
  frame=frames[len(frames)//2];frame.to_image().save(poster,quality=94)
  codec=stream.codec_context.name;fps=float(stream.average_rate)
 assert codec=='h264',(path,codec)
 MEDIA[slug]=dict(file=str(target.relative_to(OUT)),poster=str(poster.relative_to(OUT)),source=str(path.relative_to(ROOT)),sha256=sha(target),frames=len(frames),fps=fps,caption=caption)
 return target,poster

def movie(asset,x,y,w,hh):
 path,poster=asset;h.movie(path,poster,x,y,w,hh);shape=h.slide.shapes[-1]
 MOVIES.append(dict(slide=len(SLIDES),file=str(path.relative_to(OUT)),poster=str(poster.relative_to(OUT)),x=100*shape.left/h.prs.slide_width,y=100*shape.top/h.prs.slide_height,w=100*shape.width/h.prs.slide_width,hh=100*shape.height/h.prs.slide_height))

def overlay(setting,clip,registry):
 row=setting['per_clip'][clip];run=ROOT/row['run'];pred=source(run/'predictions.npz');assert sha(pred)==row['prediction_sha256'];assert sha(source(run/'run.json'))==row['run_json_sha256']
 reference=source(ROOT/registry[clip]['reference']);assert sha(reference)==row['reference_sha256']
 prepared=ROOT/registry[clip]['prepared'];source(prepared/'metadata.json')
 if clip not in INPUT_CACHE:
  source(prepared/'rgb.npy');INPUT_CACHE[clip]=np.load(prepared/'rgb.npy',mmap_mode='r')
 rgb=INPUT_CACHE[clip];records=list(csv.DictReader(reference.open()));lookup={(int(r['frame_id']),r['point_id']):r for r in records}
 with np.load(pred) as d:tracks=d['tracks'].copy();visible=d['visible'].copy();queries=d['queries'].copy();ids=list(map(str,d['point_ids']))
 assert tracks.shape[:2]==visible.shape and tracks.shape[0]<=len(rgb) and len(ids)==tracks.shape[1]
 if clip not in CONTRACTS:CONTRACTS[clip]=(queries.copy(),ids)
 else:
  np.testing.assert_array_equal(queries[:,0],CONTRACTS[clip][0][:,0]);assert ids==CONTRACTS[clip][1]
  np.testing.assert_array_equal(queries[:,1:].astype(np.float32),CONTRACTS[clip][0][:,1:].astype(np.float32))
  QUERY_DELTAS[clip]=max(QUERY_DELTAS.get(clip,0.),float(np.max(np.abs(queries[:,1:].astype(float)-CONTRACTS[clip][0][:,1:]))))
 samples=sorted(set(map(int,queries[:,0]))|{int(r['frame_id']) for r in records if int(r['frame_id'])<len(tracks)})
 slug=setting['model']+'_'+clip;path=ASSETS/(slug+'.mp4');poster=ASSETS/(slug+'.jpg');cache=ASSETS/(slug+'.json')
 evidence=dict(prediction_sha256=row['prediction_sha256'],reference_sha256=row['reference_sha256'],source_frames=samples)
 def render(t):
  image=np.array(rgb[t],copy=True)
  for j,pid in enumerate(ids):
   if t<queries[j,0]:continue
   xy=tracks[t,j];r=lookup.get((t,pid));pt=None
   if np.isfinite(xy).all() and np.max(np.abs(xy))<100000:
    pt=tuple(np.rint(xy).astype(int));color=(255,70,240) if visible[t,j] else (170,170,170)
    cv2.drawMarker(image,pt,color,cv2.MARKER_CROSS if visible[t,j] else cv2.MARKER_TILTED_CROSS,13,2)
    cv2.putText(image,pid,(pt[0]+6,pt[1]+12),cv2.FONT_HERSHEY_SIMPLEX,.45,color,1)
   gt=queries[j,1:] if t==queries[j,0] else ([float(r['x']),float(r['y'])] if r and r['state']=='visible' and r['position_labeled'].lower()=='true' else None)
   if gt is not None:
    rp=tuple(np.rint(gt).astype(int));cv2.circle(image,rp,8,(20,255,100),2)
    if pt is not None:cv2.line(image,rp,pt,(255,190,30),1)
  bar=np.full((60,image.shape[1],3),24,np.uint8)
  cv2.putText(bar,f'{NAMES[setting["model"]]} | {LABELS[CLIPS.index(clip)]} | source frame {t}',(8,22),cv2.FONT_HERSHEY_SIMPLEX,.5,(245,245,245),1)
  cv2.putText(bar,'GT review 2 fps | green ring: GT | pink +: visible | gray x: hidden',(8,47),cv2.FONT_HERSHEY_SIMPLEX,.45,(225,225,225),1)
  return np.concatenate([image,bar])
 if not path.exists():
  first=render(samples[0]);height,width=first.shape[:2]
  command=[imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{width}x{height}','-r','2','-i','pipe:0','-an','-c:v','libx264','-crf','19','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart','-threads','2',str(path)]
  with subprocess.Popen(command,stdin=subprocess.PIPE) as process:
   for t in samples:process.stdin.write(render(t).tobytes())
   process.stdin.close();assert process.wait()==0
  write(cache,evidence)
 else:assert json.loads(cache.read_text())==evidence
 Image.fromarray(render(samples[len(samples)//2])).save(poster,quality=94)
 with av.open(str(path)) as c:
  frames=sum(1 for _ in c.decode(video=0));assert frames==len(samples) and float(c.streams.video[0].average_rate)==2
 MEDIA[slug]=dict(file=str(path.relative_to(OUT)),poster=str(poster.relative_to(OUT)),source_run=row['run'],sha256=sha(path),frames=frames,fps=2,source_frames=samples,caption='GT-labelled review; inspection slideshow, not physical timing',**{k:v for k,v in evidence.items() if k!='source_frames'})
 return path,poster

def plots(settings):
 plt.rcParams.update({'font.size':12,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#16212D','text.color':'#16212D','axes.edgecolor':'#9AA5AD'})
 e1=list(csv.DictReader(source(WM/'E1_SUMMARY.csv').open()));fig,ax=plt.subplots(figsize=(9,3.6))
 for task,label,color in [('pusht','PushT','#127F91'),('bimanual_rope','Rope','#5C6C84')]:
  rows=sorted([r for r in e1 if r['stage']=='E1a' and r['task']==task],key=lambda r:int(r['condition'].replace('history','')))
  ax.plot([int(r['condition'].replace('history','')) for r in rows],[float(r['source_macro_mse']) for r in rows],'-o',label=label,color=color,lw=2.5)
 ax.set_xticks([1,2,5,9]);ax.set_xlabel('Available context slots');ax.set_ylabel('Source-macro RGB MSE');ax.legend(frameon=False);fig.tight_layout();fig.savefig(ASSETS/'history.png',dpi=180);plt.close(fig)
 h1=read(WM/'H1_AUDITED_RESULTS.json')['h1'];fig,ax=plt.subplots(figsize=(8.5,3.4))
 for i,r in enumerate(h1):
  m=r['mean_difference'];ax.errorbar(m,i,xerr=[[m-r['ci95_low']],[r['ci95_high']-m]],fmt='o',color='#B75A31',capsize=6,markersize=8);ax.text(m+.023,i,f'{m:+.3f}',va='center')
 ax.axvline(0,color='#A0AAB3',lw=1);ax.set_yticks(range(2),[r['kind'].title() for r in h1]);ax.set_xlim(-.04,.52);ax.set_ylim(-.6,1.6);ax.set_xlabel('Normalized clipped 3D EPE: bank minus selected control');fig.tight_layout();fig.savefig(ASSETS/'readout.png',dpi=180);plt.close(fig)
 fig,axes=plt.subplots(1,2,figsize=(9.5,3.5),sharey=True)
 for ax,kind in zip(axes,['rope','rigid']):
  d=read(WM/f'E5_{kind.upper()}_INTERIM.json');values=[]
  for intervention in ['native','swap_old8','right_anchor31','wrong_anchor31']:
   r=next(r for r in d['rows'] if r['intervention']==intervention and r.get('window',r.get('metric'))=='epe72_95' and r.get('condition','occlusion')=='occlusion');values.append(r.get('absolute_epe',r.get('mean')))
  ax.bar(range(4),values,color=['#8B98A5','#8B98A5','#127F91','#B75A31'],width=.6);ax.set_xticks(range(4),['Native','Old-8\nswap','Correct\nanchor','Wrong\nanchor']);ax.set_title(kind.title());ax.set_ylim(0,.72)
  for i,v in enumerate(values):ax.text(i,v+.012,f'{v:.4f}',ha='center',fontsize=10)
 axes[0].set_ylabel('Normalized clipped 3D EPE');fig.tight_layout();fig.savefig(ASSETS/'counterfactual.png',dpi=180);plt.close(fig)
 fig,ax=plt.subplots(figsize=(10,3.8));values=[100*s['per_clip'][CLIPS[2]]['pck4'] for s in settings if s['group']=='main'];labels=[s['label'].replace('Chat UI ','').replace(' continuous','') for s in settings if s['group']=='main'];ax.barh(range(len(values)),values,color='#127F91');ax.set_yticks(range(len(values)),labels,fontsize=10);ax.invert_yaxis();ax.set_xlabel('Wiping PCK@4 (%)');ax.set_xlim(0,10)
 for i,v in enumerate(values):ax.text(v+.12,i,f'{v:.2f}',va='center',fontsize=10)
 fig.tight_layout();fig.savefig(ASSETS/'wiping.png',dpi=170);plt.close(fig)


def build():
 allmodels=read(ROOT/'docs/experiments/2026-10-27-long-memory/ALL_MODELS.json');settings=allmodels['settings'];main=[s for s in settings if s['group']=='main'];assert len(main)==12
 registry=read(ROOT/'results/tracker_comparison_jobs.json')['clips'];plots(settings)
 new('Tracking Under Occlusion','Weekly progress: six-video tracking audit and IWS state-memory diagnostics')
 text('Track the same physical point.',.75,2.45,11.8,.8,size=34,bold=True,color=ACCENT)
 node('Six-video audit',.8,4.0,3.1);arrow(3.95,4.37,4.6,4.37);node('IWS diagnostics',4.75,4.0,3.2);arrow(8.0,4.37,8.65,4.37);node('Causal memory tests',8.8,4.0,3.6)
 small('Completed evidence only. New experiments will be added after validation.',6.35)
 notes('This week connects two parts of the project. We first revisit the six manually annotated videos and compare all completed tracking settings under the same sparse reference. We then move from tracking observed pixels to predicting physical state with IWS. The central question is whether information about the same physical object survives temporary loss of visibility. The current results contain useful engineering checks and negative diagnostics, but they do not establish a general memory-capacity limitation. I will distinguish the released pretrained models from our separately trained simulation models throughout. New pretrained adaptation and natural-occlusion experiments are intentionally excluded from this version because they are still being validated.',DOC/'SOURCES.json',WM/'REDESIGN_AND_VALID_CLAIMS_zh_TW.md')
 new('Six videos, twelve primary settings','PCK@4 (%) | Three deformable clips, three rigid clips | Equal video weighting')
 alias={'vggt_tapip3d_continuous':'VGGT + TAPIP3D (cont.)','trackon2':'Track-On2 / DINOv2','trackon2_dinov3':'Track-On2 / DINOv3'}
 access=lambda s:'Chat' if s['model']=='chat_gpt6_high' else 'Offline' if s['model'] in ['bootstapir','vggt_tapip3d_continuous'] else 'Win16' if s['model'] in ['alltracker','cotracker3_online'] else 'Causal'
 rows=[[alias.get(s['model'],s['label']),access(s)]+[f'{100*s["per_clip"][c]["pck4"]:.2f}' for c in CLIPS]+[f'{100*s["macro"]["pck4"]:.2f}'] for s in main]
 table(['Model','Access']+LABELS+['Macro'],rows,[3.03,1.03]+[1.16]*7,y=2.17,row_h=.34,size=15.5)
 small('Different temporal access and input sampling: descriptive comparison, not a controlled ranking.')
 notes('These are all twelve primary settings, without sorting them into an overall leaderboard. Each cell is PCK at a strict four-pixel threshold after scaling each coordinate axis to a 256 by 256 grid. The six-video macro gives each video equal weight. It is not a pooled average over all annotations, because the shirt has many more labels than the other clips. Chat uses sparse batches and can see later target images within a batch. Some trackers are strictly causal, others use windows or full-sequence future information. These differences are part of the experiment conditions. The labels are single-annotator sparse 2D development references, so this table cannot support a general SOTA or deformability-causality claim.',ROOT/'docs/experiments/2026-10-27-long-memory/ALL_MODELS.json',ROOT/'docs/experiments/2026-10-27-long-memory/ALL_MODELS.csv')
 new('Sampling, support, and incomplete settings','All additional completed conditions remain visible; missing runs are N/A')
 other=[s for s in settings if s['group']!='main'];rows=[]
 short={'vggt_tapip3d_progressive':'VGGT + TAPIP3D prog.','dino_support':'DINO64 + TAPIP3D','uniform_support':'Uniform64 + TAPIP3D','cotracker3_offline':'CoTracker3 offline'}
 for s in other:
  rows.append([short.get(s['model'],s['label']),('Sparse' if s['condition']=='chat_sparse' else 'Partial' if not s['complete_six'] else 'Support' if s['model'].endswith('support') else 'Native')]+[f'{100*s["per_clip"][c]["pck4"]:.2f}' if c in s['per_clip'] else 'N/A' for c in CLIPS]+[f'{100*s["macro"]["pck4"]:.2f}' if s['complete_six'] else 'N/A'])
 rows.append(['ReTracker full/light','Unavail.']+['N/A']*7)
 table(['Model','Condition']+LABELS+['Macro'],rows,[3.03,1.03]+[1.16]*7,y=2.3,row_h=.43,size=14.5)
 small('Sparse schedules match sampled images, not Chat batch lookahead. Support controls add 64 queries.')
 notes('This page completes the inventory. TAPTRv3, SPOT and MFTIQ were also run on the same sparse image schedule used for Chat. Matching sampled images does not remove Chat batch lookahead or make the architectures equal-compute. Progressive TAPIP3D and the two support-point controls remain separate configurations. The support controls add sixty-four queries, so they are not pure replacements under an equal query budget. The historical CoTracker3 offline run covers only one clip and receives no six-video macro. ReTracker is unavailable because checkpoint retrieval failed; N/A is not zero accuracy. Keeping these rows prevents missing and unsuccessful execution states from disappearing from the weekly report.',ROOT/'docs/experiments/2026-10-27-long-memory/ALL_MODELS.json')
 for model in MODELS:
  setting=next(s for s in main if s['model']==model)
  new(NAMES[model],ACCESS[model]+' | Fixed GT-review scenes; click a video to play',section='MODEL VISUAL REVIEW')
  for i,clip in enumerate(SHOW):
   asset=overlay(setting,clip,registry);x=.65+4.18*i
   text(LABELS[CLIPS.index(clip)],x,2.25,3.98,.4,size=23,bold=True)
   movie(asset,x,2.82,3.98,2.9)
   text(f'PCK@4  {100*setting["per_clip"][clip]["pck4"]:.2f}%',x,5.95,3.98,.42,size=21,color=ACCENT,bold=True)
  small(f'Six-video macro: {100*setting["macro"]["pck4"]:.2f}% | Green ring: GT; pink +: predicted visible; gray x: predicted hidden.',6.55)
  specific={'chat_gpt6_high':'The model name is the user-reported Chat UI label, not a verified API identity. Inputs contain up to six target images per batch and allow within-batch future access. Its strong tray and cube scores do not make it a causal frame-by-frame tracker.','taptrv3':'TAPTRv3 has the highest six-video macro among the tested native causal settings. We used the released R18 streaming path and a PyTorch MSDA reference; global matching is still marked TODO upstream. This is not a universal long-memory benchmark.','trackonr':'Track-On-R is a strong general causal baseline in this audit. The examples help separate an improvement in some observed-image tracks from an explanation of persistent hidden state. We have not isolated its memory mechanism in a same-backbone causal ablation.','tapnextpp':'TAPNext++ provides another general causal reference. Its shirt and rigid-object behavior differs across clips. The point of this page is to inspect where predictions follow the original material location, remain on the background, or attach to another visually plausible region.','bootstapir':'BootsTAPIR is an offline baseline and can use future RGB. Its scores must therefore be read under a different information budget from strictly causal models. We retain that advantage explicitly instead of calling the table an equal-input ranking.'}[model]
  notes('The three videos on this page are the same Paper, Shirt and Tray scenes used on every model page. They are generated from saved predictions and unchanged human labels; no model is rerun for this presentation. Only actually annotated frames and initialization frames appear, at two frames per second for inspection. That playback rate is not physical time. Green rings mark the human reference, pink crosses mark predictions classified visible, and gray crosses retain hidden predictions so that errors are not visually suppressed. '+specific+' The six-video macro is descriptive. Wiping remains a shared failure case and is shown separately rather than omitted from the scores.',ROOT/'docs/experiments/2026-10-27-long-memory/ALL_MODELS.json',ROOT/'docs/experiments/2026-10-26-chat-tracking/TEMPORAL_ACCESS_zh_TW.md')
 new('Wiping remains a shared failure case','Sparse reference: 49 valid visible-position samples after the query')
 h.picture(ASSETS/'wiping.png',.7,2.15,8.2,4.3)
 text('A shared failure\nmotivates a\ncontrolled diagnosis.',9.15,2.65,3.4,2.6,size=25,bold=True,color=ACCENT)
 small('Sparse labels cannot determine precise recovery latency. Material identity still requires adjudication.')
 notes('On the wiping clip, all primary settings remain near the floor on the current sparse reference. The strongest primary values are still only a few percent at this threshold. This matters because a model that looks good on several rigid clips can still fail badly when the original cloth point becomes difficult to identify. But the observation alone does not identify a memory mechanism. The object, motion, visibility, camera and annotation density differ across videos. We also cannot infer precise recovery latency from sparse labels. The next question is therefore not simply which tracker has the largest score, but how to build controlled situations where past information is necessary and can be intervened on.',ROOT/'docs/experiments/2026-10-27-long-memory/ALL_MODELS.json')
 new('What does IWS predict?','An action-conditioned latent dynamics model with a sliding history')
 for label,x,w in [('RGB',.7,1.45),('Encoder',2.7,1.8),('Latent history',5.05,2.5),('Dynamics',8.1,1.9),('Decoder',10.6,2.0)]:node(label,x,3.1,w)
 for a,b in [(2.18,2.65),(4.53,5.0),(7.58,8.05),(10.04,10.55)]:arrow(a,3.47,b,3.47)
 text('Actions',8.12,2.35,1.85,.5,size=22,color=ACCENT,bold=True)
 text('Predicted RGB',10.6,4.05,2.0,.4,size=18,color=ACCENT)
 from lxml import etree
 points=[(9.05,3.86),(9.05,4.35),(6.3,4.35),(6.3,3.86)]
 for j,((x1,y1),(x2,y2)) in enumerate(zip(points,points[1:])):
  connector=h.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(x1),Inches(y1),Inches(x2),Inches(y2));connector.line.color.rgb=RGBColor.from_string(ACCENT);connector.line.width=Pt(1.7)
  h.draw.line((round(x1*h.S),round(y1*h.S),round(x2*h.S),round(y2*h.S)),fill=h.rgb(ACCENT),width=3)
  if j==2:
   end=etree.SubElement(connector.line._get_or_add_ln(),'{http://schemas.openxmlformats.org/drawingml/2006/main}tailEnd');end.set('type','triangle')
   h.draw.polygon([(round(x2*h.S),round(y2*h.S)),(round((x2-.06)*h.S),round((y2+.12)*h.S)),(round((x2+.06)*h.S),round((y2+.12)*h.S))],fill=h.rgb(ACCENT))
 text('Feed the next latent back into history.',3.95,4.85,7.8,.7,size=25,bold=True)
 small('The model predicts images. Material-point coordinates require a separately trained state readout.')
 notes('IWS first compresses RGB with an encoder. The dynamics model uses a short ordered latent history and action conditioning to produce a new latent, which is fed back into the sliding history for subsequent predictions. A decoder generates the displayed RGB. In the audited configuration the effective history contains nine slots. This window does not automatically imply a nine-frame memory limit because generated latents could carry information forward. Conversely, an image that looks plausible does not establish correct physical state. The released model has no built-in output for our eight material points. We train separate probes or state heads to evaluate those quantities. The diagram describes the model family; checkpoint provenance and experimental information access are specified on the next pages.',WM/'PLAN_zh_TW.md',ROOT/'scripts/world_memory/forecast.py')
 new('Released IWS in its original domain','Complete released checkpoints | Actual frame0 initializes the model; displayed frames32–95 are generated')
 for i,task in enumerate(['bimanual_rope','pusht']):
  asset=video_asset(WM/f'media/pretrained_examples_v1/{task}_released_native.mp4','released_'+task,'Original-domain pretrained replay; actual vs generated')
  text('Rope' if i==0 else 'PushT',.7+6.35*i,2.22,5.9,.4,size=24,bold=True)
  movie(asset,.65+6.35*i,2.85,6.0,3.4)
 small('Recorded robot FK conditioning. These examples have no independent material-point 3D GT.')
 notes('These are the full released pretrained models in their original real-robot domains, taken from already audited E1a caches. The examples were fixed to episode zero, sampling seed zero and history nine rather than chosen as the best-looking outputs. Only actual frame zero initializes the rollout; frames one through thirty-one are already generated before the displayed segment begins. The conditioning follows recorded robot forward kinematics at image timestamps, not a policy newly deployed in a closed loop. The generated scenes retain recognizable real-world appearance, but there are still location and shape differences. These examples are different from our simulation checkpoints and cannot be directly ranked against them because domains, controls and initialization information differ.',WM/'PRETRAINED_BASELINES_zh_TW.md',WM/'media/pretrained_examples_v1/manifest.json')
 new('Two domains, two distinct evidence paths','Official-domain checks and controlled physical-GT experiments answer different questions')
 h.box(.7,2.5,11.9,1.35,PALE)
 text('Released pretrained IWS',.95,2.7,4.2,.4,size=25,bold=True,color=ACCENT)
 text('E0 execution checks  →  E1 history  →  E2 observation protocols',.95,3.25,11.2,.4,size=20)
 h.box(.7,4.2,11.9,1.55,PALE)
 text('Separate simulation-trained IWS',.95,4.4,8.9,.45,size=25,bold=True,color=ORANGE)
 text('E3 physical GT  →  E4 readout  →  E5 interventions  →  E6 memory candidates',.95,5.05,11.2,.45,size=19)
 small('Simulation dynamics were trained from scratch; baseline visual competence did not pass review.')
 notes('The experiment ladder separates engineering validity, readable state information, causal use of history and added memory mechanisms. E0 to E2 use complete released weights on official data. E3 onward introduced a controlled simulator to obtain exact material identities and physical coordinates, with a shared adapted autoencoder and separately initialized dynamics. Those simulation dynamics were trained from scratch for three thousand updates. The label native on those videos means no extra E6 residual memory; it does not mean the released checkpoint. Our initial gates checked physics stability and codec reconstruction but were insufficient for clean long-horizon dynamics. The failure of both simulation baselines limits memory-specific interpretations of E4 to E6.',WM/'EXPERIMENTS_zh_TW.md',WM/'RESEARCH_VALIDITY_REVIEW_zh_TW.md')
 new('More context improves released-model prediction','E1: five development sources per task; three paired sampling seeds')
 h.picture(ASSETS/'history.png',.85,2.15,11.5,3.9)
 text('Joint image/action context changes; memory capacity remains untested.',.85,6.25,11.6,.7,size=22,bold=True,color=ACCENT)
 notes('We varied the effective context length across one, two, five and nine slots while using the released checkpoints and paired sampling seeds. The average RGB error decreases with more context on both tasks. For PushT the one-slot mean is about 0.01146 and the nine-slot mean about 0.00248; for Rope the corresponding values are about 0.00989 and 0.00320. Five physical source episodes per task are the independent development units; repeated sampling seeds do not multiply that sample size. Truncation also shortens action history, so this is a joint temporal-context intervention. It does not establish that hidden physical state is correct, that deformable objects require more capacity, or that a model trained for shorter context would behave the same way.',WM/'E1_SUMMARY.csv',WM/'E1_ANALYSIS.json',WM/'E1_RESULTS.md')
 new('Masking outputs is different from changing history','E2: display/observation controls | Later simulation: conditional native forecasts')
 for i,(title,body) in enumerate([('P0  Output only','Generated latent stays intact'),('P1  Observe after prediction','Actual or masked RGB updates history'),('P2  Sim forecast','Generated state + announced mask bit')]):
  x=.7+i*4.22;node(title,x,2.75,3.9,1.05,True);text(body,x+.08,4.1,3.75,1.45,size=22)
 small('P0 changed no latents in the checked16-step control. P1 scores before injecting the current observation.')
 notes('A gray rectangle can correspond to different experiments. P0 changes only the displayed image and cannot directly alter the latent trajectory; that invariance was checked. P1 first saves a prediction and then inserts an actual observation, possibly masked, into history. P2 is a native open-loop forecast conditioned on a scheduled mask bit and receives no new actual RGB after the prefix. The E2 campaign used eighty-four observation-injection branches on official data; together with E1 the two-hundred-forty-branch audit checked artifacts and protocol alignment. These operations must not be pooled into a claim about natural occlusion. In particular, if every history slot is replaced by the same masked observation, later identical inputs are imposed by the interface, not a discovery that a recurrent generated state forgot.',WM/'E2_RESULTS.md',WM/'E2_ANALYSIS.json',WM/'REDESIGN_AND_VALID_CLAIMS_zh_TW.md')
 new('State readout did not beat simple controls','E4 / H1 | Positive values mean the generated-bank probe is worse')
 h.picture(ASSETS/'readout.png',.9,2.45,11.6,3.15)
 text('Reliable negative evidence for these checkpoints and readouts.',.85,6.05,11.6,.65,size=23,bold=True,color=ACCENT)
 small('100 sources/kind; training seeds averaged within source;95% source bootstrap CI; Holm p≈0.0002.')
 notes('We trained small readouts on frozen generated states and compared them with controls selected using validation data only. The primary contrast is normalized clipped three-dimensional endpoint error for the ordered latent-bank probe minus the selected control during L18 masking. The rigid difference is approximately plus 0.424 and the rope difference plus 0.198, with source-level intervals entirely above zero. Each kind has one hundred independent test sources; the three training seeds are first averaged within each source. The family contains two primary tests and uses Holm adjustment. Independent numeric readback has completed. This is negative evidence for the current checkpoints, pooling, readout family and budget. It neither proves that all latent information is absent nor identifies memory capacity as the cause.',WM/'H1_AUDITED_RESULTS.json',WM/'H1_AUDITED_RESULTS_zh_TW.md')
 new('No semantic rescue from history interventions','E5 | Forty paired worlds per kind; L40; displayed error after the mask ends')
 h.picture(ASSETS/'counterfactual.png',.8,2.2,11.8,3.85)
 small('Correct and wrong anchors behave similarly. Current baseline failure limits semantic-memory interpretation.',6.45,color=ORANGE)
 notes('The existing counterfactual cohort contains forty paired rigid worlds and forty paired rope worlds with different initial physical states, matched masked observations and subsequent actions. We tested older-slot swaps, full swaps, sham operations, round trips and insertion of a previously observed anchor. The displayed values are descriptive normalized clipped state errors at frames seventy-two through ninety-five, averaged across the same physical pairs and training seeds. Correct and wrong anchors have almost identical results here. The intervention implementation was checked, including exact sham and full-swap invariants, but that does not turn these negative outputs into a universal causal conclusion. The baseline is already inaccurate and the anchor is inserted only once. This is not the proposed cloth left-over-right versus right-over-left experiment.',WM/'E5_ROPE_INTERIM.json',WM/'E5_RIGID_INTERIM.json',WM/'H1_AUDITED_RESULTS.json')
 for kind in ['rope','rigid']:
  new(kind.title()+': separate reconstruction from forecasting','Same checkpoint and source | L0 | AE and one-step receive privileged observations')
  asset=video_asset(WM/f'media/foundation_v1/{kind}_occlusion_contact_L0.mp4','foundation_'+kind,'GT | AE current RGB | one-step actual past9 | open-loop')
  movie(asset,.65,2.45,12.0,3.8)
  small('GT → AE → One-step → Open-loop. Fix basic dynamics before attributing failure to memory.')
  notes('This fixed validation source diagnoses where visible failure begins. From left to right the panels show the actual simulator reference, current-image autoencoder reconstruction, one-step prediction using the actual previous nine images, and an open-loop rollout initialized from the real prefix. AE sees the current image and one-step repeatedly sees actual post-prefix history, so both are privileged diagnostic controls, not competing memory methods. The first one-step and open-loop latent are required to match exactly, with the same action and random streams. Reconstruction already has some tool-color and detail errors, one-step prediction is also imperfect, and repeated self-generated history is substantially worse. Across the complete twenty-four-case diagnostic, all saved per-frame metrics and video frame counts were independently checked. The evidence supports fixing general dynamics and closed-loop distribution problems first; it does not isolate a unique memory failure.',WM/'FOUNDATION_RESULTS.json',WM/'FOUNDATION_RESULTS_zh_TW.md')
 new('What the evidence supports','Keep execution evidence, negative results and causal claims separate')
 for i,(head,body) in enumerate([('Verified','Released-model execution\nHistory affects RGB prediction\nAudited negative readout results'),('Limited','Weak simulation interaction\nClean rollout failure\nReadout/representation confounds'),('Not established','Memory-capacity bottleneck\nNatural-occlusion recovery\nStructured-memory improvement')]):
  x=.7+4.22*i;text(head,x,2.6,3.9,.55,size=26,bold=True,color=ACCENT if i==0 else ORANGE if i==1 else INK);text(body,x,3.55,3.85,2.25,size=22)
 notes('The weekly conclusion is intentionally narrower than a claim that IWS lacks world memory. The released-model execution checks and the official-data history-length results remain valid. The current simulation probes fail to beat simple controls, and the counterfactual interventions did not provide reliable semantic rescue under the tested conditions. Those negative measurements are worth preserving. Their interpretation is limited by weak rope interaction, imperfect clean forecasts, the synthetic masking interface, short training clips and the chosen readouts. Eighteen matched memory modules have completed training, but full cohort evaluation and the complete proposed object-state memory are unfinished. We have not established a general deformable-versus-rigid memory effect, ruled out all distribution shift, or demonstrated a successful natural-occlusion method.',WM/'REDESIGN_AND_VALID_CLAIMS_zh_TW.md',WM/'E6_TRAINING_COMPLETION.json')
 new('Next: natural occlusion and causal memory tests','Planned: visible history → natural occlusion → hidden state → reappearance')
 for i,(title,body) in enumerate([('A  History ablation','Full / short / corrupted\nPersistent pre-occlusion anchor'),('B  Matched folds','Same current view + actions\nDifferent hidden cloth state'),('C  Structured memory','Global recurrence vs point state\nMatched labels and compute')]):
  x=.7+4.22*i;node(title,x,2.8,3.9,.8,True);text(body,x+.05,4.05,3.8,1.7,size=22)
 small('Prerequisite: meaningful GT interaction and a competent clean baseline. New results are not included yet.')
 notes('The revised main experiment starts with a visible object, then an occlusion created by three-dimensional environment geometry, prediction while the object is hidden, and natural reappearance. Before any memory claim, the physical trajectory must contain nontrivial motion or deformation and the unoccluded baseline must be competent. Experiment A compares full, short, corrupted and persistently retained pre-occlusion information on the same scene, actions and random seed. Experiment B constructs matched cloth folds with the same current visible observations and later actions but distinct hidden material configurations, followed by memory swaps and semantic accuracy tests. Experiment C compares global recurrent and explicit point-state memories under matching labels, capacity and compute. Newly running adaptation and physical development jobs are not reported as completed results in this deck.',WM/'REDESIGN_AND_VALID_CLAIMS_zh_TW.md')
 assert len(SLIDES)==20
 # Technical appendix, before the two user-reserved pages.
 new('A1  Reference and metric definitions','Sparse 2D development audit; immutable material-point queries',section='TECHNICAL APPENDIX')
 table(['Clip']+LABELS,[['Visible positions','79','642','49','109','131','91']],[3.0]+[1.5]*6,y=2.25,row_h=.5,size=17)
 bullets(['PCK@4: strict distance <4 after per-axis 256 scaling.','δ avg: mean PCK at 1/2/4/8/16; AJ also scores visibility.','GT-visible positions count even when prediction says hidden.'],y=3.5,size=21,gap=.95)
 notes('The original six references are sparse, manually annotated two-dimensional development sources with fixed point identities. Query frames and ambiguous entries are excluded from scored denominators. PCK scales x and y separately to a two-hundred-fifty-six coordinate grid and uses a strict less-than threshold. Delta average is the arithmetic mean across five thresholds. Average Jaccard combines correct visible locations with false-positive penalties, while visibility accuracy and missing-coordinate rate are reported separately. A predicted-hidden point still receives position evaluation when GT is visible; missing coordinates are failures. There is no interpolation between human labels. These references do not validate metric 3D tracking or precise recovery latency.',ROOT/'docs/experiments/2026-10-27-long-memory/ALL_MODELS_zh_TW.md')
 new('A2  All complete settings: complementary metrics','Six-video equal-weight macro (%) | Numeric table',section='TECHNICAL APPENDIX')
 rows=[]
 for s in settings:
  if not s['complete_six']:continue
  m=s['macro'];name=alias.get(s['model'],short.get(s['model'],s['label']))+(' / sparse' if s['condition']=='chat_sparse' else '')
  rows.append([name]+[f'{100*m[k]:.2f}' for k in ['pck4','delta_avg','average_jaccard','visibility_accuracy','missing_rate']])
 table(['Setting','PCK@4','δ avg','AJ','Visibility','Missing'],rows,[5.1,1.4,1.4,1.4,1.4,1.4],y=2.12,row_h=.235,size=12.5)
 small('N/A and partial settings remain on slide 3. All predictions are finite here; finite does not mean correct.')
 notes('This appendix retains complementary metrics for every complete setting. Position, visibility and missing coverage answer different questions. A system can have finite coordinates throughout and still drift badly, or classify visibility well without locating the original material point. The eighteen complete configurations include primary systems, sparse-schedule variants and support-query controls. Scores remain equal-weight six-video macros. No threshold is reselected for the presentation. The full per-clip numerators, denominators and unrounded values are available in the accompanying CSV and source reports. Missing or unavailable runs are handled on the earlier inventory page rather than assigned artificial zero scores.',ROOT/'docs/experiments/2026-10-27-long-memory/ALL_MODELS.json')
 new('A3  Temporal access is part of the condition','Input schedules and future-image access differ',section='TECHNICAL APPENDIX')
 table(['Condition','Information available'],[['Chat UI','Sparse targets; up to 6 per batch; batch lookahead'],['Native causal','All observed frames; no later RGB'],['Window16 / step8','Window lookahead'],['Offline','Full-sequence future RGB'],['Chat-sparse control','Same image sampling; causal update order']],[3.6,8.5],y=2.5,row_h=.65,size=19)
 notes('Temporal access is an experimental condition rather than a footnote to ignore when choosing a winner. Chat uses groups of sparse target images and may reason using a later target within the same batch. Native causal systems process every available frame without later RGB. CoTracker3 online and AllTracker use a sixteen-frame window with eight-frame steps, which permits window lookahead. Offline methods receive the full sequence. The chat-sparse tracker controls match which images are sampled, but do not give those trackers Chat batch lookahead or an explicit extra delta-time input. These differences prevent a controlled causal statement about model architecture or memory from the six-video score table alone.',ROOT/'docs/experiments/2026-10-26-chat-tracking/TEMPORAL_ACCESS_zh_TW.md',ROOT/'docs/experiments/2026-10-27-long-memory/PROTOCOL_zh_TW.md')
 new('A4  IWS settings and reference access','Released checks and separate simulation training are not pooled',section='TECHNICAL APPENDIX')
 table(['Item','Registered setting'],[['Released replay','Full official checkpoints; math SDPA audit'],['Simulation codec','Released rope warmstart + 500 adaptation updates'],['Simulation dynamics','Scratch; 3000 updates; 10-frame clips; 600 sources/kind'],['State reference','8 fixed geometry/local-coordinate material points'],['Native forecast','Observed prefix 0–31; generated 32–95'],['Synthetic masking','ROI [8:120]²; known seventh action bit']],[3.6,8.5],y=2.3,row_h=.59,size=17)
 notes('The physical simulator uses fixed geometry and local surface coordinates to retain each point identity. GT coordinates and visibility are evaluator references or train-only supervision, not test-state initialization. The original simulation autoencoder was warmstarted from the released rope encoder and decoder and adapted for five hundred updates. Each dynamics model was initialized separately and trained for three thousand updates on ten-frame clips. Native evaluation uses a real prefix through frame thirty-one and then sixty-four generated steps; there is no real reappearance image injected when the mask bit turns off. The short clips, weak rope contact and imperfect clean rollout are substantial limitations. The new pretrained adaptation and natural geometry experiments are separate ongoing work.',WM/'E3_SETUP.md',WM/'FOUNDATION_PROTOCOL_zh_TW.md',WM/'RESEARCH_VALIDITY_REVIEW_zh_TW.md')
 new('A5  Readout and intervention result scope','Normalized clipped 3D EPE; lower is better',section='TECHNICAL APPENDIX')
 table(['H1 bank−selected control','Mean difference','95% source CI'],[['Rigid','+0.424192','[+0.407310,+0.440533]'],['Rope','+0.198218','[+0.195325,+0.201193]']],[5.0,2.5,4.6],y=2.4,row_h=.58,size=18)
 bullets(['100 independent sources/kind; 3 training seeds averaged within source.','10,000 bootstrap/sign-permutation draws; Holm adjustment across 2 tests.','E5: 40 pairs/kind; negative rescue remains checkpoint-specific.'],y=4.5,size=19,gap=.65)
 notes('The H1 analysis selects the comparator using validation, averages the three training seeds within each physical test source and computes source-level paired uncertainty. The two primary contrasts use ten thousand bootstrap and sign-permutation draws with Holm adjustment across object kinds. Positive bank-minus-control differences are worse, not evidence of a successful probe. The independent readback verifies saved positions, visibility, RGB metrics, source and model hashes and intervention invariants. Some unsaved historical banks cannot be independently reconstructed. E5 uses forty repeated physical pairs per kind, not one hundred twenty independent examples from three training seeds. Its descriptive means do not establish the full H2 family or a general causal memory limitation.',WM/'H1_AUDITED_RESULTS.json',WM/'H1_AUDITED_RESULTS_zh_TW.md')
 new('A6  Memory candidates: fits and measured cost','Completed fits and engineering cost; no complete-cohort improvement claim',section='TECHNICAL APPENDIX')
 costs=list(csv.DictReader(source(WM/'E6_COST_SUMMARY.csv').open()));rows=[]
 for method in ['native_bank','ff','gru','slots']:
  values=[next(r for r in costs if r['kind']==k and r['method']==method) for k in ['rope','rigid']]
  rows.append([{'native_bank':'Native + probe','ff':'FF control','gru':'Global GRU','slots':'Material slots'}[method]]+[f'{float(r["total_mean_seconds"]):.3f}' for r in values]+[f'{max(float(r["peak_allocated_gib"]) for r in values):.3f}'])
 table(['Method','Rope: 64 frames (s)','Rigid: 64 frames (s)','Peak allocated (GiB)'],rows,[3.5,2.9,2.9,2.8],y=2.5,row_h=.57,size=17)
 small('18/18 modules trained; full evaluation unfinished. One source/kind, 3 timing repeats, H200; decoder dominates.',6.35)
 notes('All eighteen registered feed-forward, global GRU and recurrent material-slot modules completed their prescribed training and checkpoint verification. This is not a complete-cohort accuracy result, and the current slots are not the full explicit position, velocity, feature and confidence design. All three candidates share train-only auxiliary state and visibility labels with similar parameter counts; the feed-forward control is necessary to separate recurrence from extra supervision. The timing table is an engineering measurement on one predetermined validation source per kind with three repeated fixed-noise timings on one H200 class. It excludes model and input loading and file writing, and native probes and memory heads have different CPU/GPU paths and prefix burn-in. Torch allocated memory is not the full device footprint.',WM/'E6_TRAINING_COMPLETION.json',WM/'E6_COST_SUMMARY.csv',WM/'E6_COST_PROFILES.json')
 for title in ['IWS Web Demo — PushT Failure Cases','IWS Web Demo — Rope Routing Failure Cases']:
  new(title,blank=True);notes('Reserved for the presenter’s own web-demo recordings and observations. No failure mechanism, screenshot or measurement has been fabricated for this page.')
 assert len(SLIDES)==28 and all(s['blank'] for s in SLIDES[-2:])


def save():
 pptx=OUT/'Weekly_Progress_EN.pptx';h.prs.save(pptx)
 for i,image in enumerate(h.slides,1):image.save(PREV/f'slide_{i:02d}.jpg',quality=92)
 h.slides[0].save(OUT/'Weekly_Progress_Static_Preview.pdf',save_all=True,append_images=h.slides[1:],resolution=h.S)
 sheet=Image.new('RGB',(1600,math.ceil(len(SLIDES)/4)*250),'#E8ECEF');draw=ImageDraw.Draw(sheet)
 for i,image in enumerate(h.slides):
  x=(i%4)*400;y=(i//4)*250;sheet.paste(image.resize((400,225)),(x,y));draw.text((x+8,y+229),f'{i+1:02d}  {SLIDES[i]["title"][:48]}',fill='#16212D')
 sheet.save(OUT/'contact_sheet.jpg',quality=94)
 script='\n\n'.join(f'## Slide{i+1:02d}: {s["title"]}\n\n{s["notes"]}\n\nSources:\n'+'\n'.join('- '+p for p in s['sources']) for i,s in enumerate(SLIDES))
 (DOC/'SPEAKER_NOTES_EN.md').write_text('# Weekly Progress — Speaker Notes\n\n'+script+'\n')
 shutil.copyfile(DOC/'SPEAKER_NOTES_EN.md',OUT/'SPEAKER_NOTES_EN.md')
 (DOC/'SLIDE_TEXT_EN.md').write_text('\n\n'.join(f'## {i+1:02d}\n\n'+'\n\n'.join(t) for i,t in enumerate(h.all_text))+'\n')
 write(DOC/'deck_content.json',SLIDES);write(OUT/'media_manifest.json',MEDIA);write(DOC/'media_manifest.json',MEDIA)
 parts=[]
 for i,s in enumerate(SLIDES,1):
  overlays=''.join(f'<video controls preload="none" playsinline poster="{html.escape(m["poster"])}" style="left:{m["x"]:.5f}%;top:{m["y"]:.5f}%;width:{m["w"]:.5f}%;height:{m["hh"]:.5f}%" src="{html.escape(m["file"])}"></video>' for m in MOVIES if m['slide']==i)
  parts.append(f'<section class="slide" data-note="{html.escape(s["notes"],quote=True)}"><img src="previews/slide_{i:02d}.jpg" alt="{html.escape(s["title"])}">{overlays}</section>')
 page='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Weekly Progress</title><style>body{margin:0;background:#e8ecef;font-family:Arial,sans-serif;color:#16212d}nav{display:flex;gap:12px;align-items:center;padding:10px 18px}button{font:16px Arial;background:white;border:1px solid #ccd4db;padding:8px 14px;cursor:pointer}.slide{display:none;position:relative;aspect-ratio:16/9;max-width:1400px;margin:auto;background:white}.slide.active{display:block}.slide>img{display:block;width:100%;height:100%}.slide video{position:absolute;object-fit:contain;background:white}#notes{max-width:1150px;margin:20px auto;padding:22px;background:white;white-space:pre-wrap;line-height:1.6}</style><nav><button onclick="go(-1)">Previous</button><span id="count"></span><button onclick="go(1)">Next</button><button onclick="toggleNotes()">Speaker notes</button><button onclick="document.querySelector('.active').requestFullscreen()">Fullscreen</button><a href="Weekly_Progress_EN.pptx">PPTX</a><a href="Weekly_Progress_Static_Preview.pdf">PDF preview</a></nav>'''+''.join(parts)+'''<aside id="notes" hidden></aside><script>const slides=[...document.querySelectorAll('.slide')];let n=0;function show(){slides.forEach((s,i)=>{s.classList.toggle('active',i===n);if(i!==n)s.querySelectorAll('video').forEach(v=>v.pause())});document.querySelector('#count').textContent=`${n+1} / ${slides.length}`;document.querySelector('#notes').textContent=slides[n].dataset.note;history.replaceState(null,'',`#s${n+1}`)}function go(d){n=Math.max(0,Math.min(slides.length-1,n+d));show()}function toggleNotes(){document.querySelector('#notes').hidden=!document.querySelector('#notes').hidden}document.addEventListener('keydown',e=>{if(['ArrowRight','PageDown'].includes(e.key)){e.preventDefault();go(1)}if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();go(-1)}});let m=location.hash.match(/^#s(\d+)$/);if(m)n=Math.max(0,Math.min(slides.length-1,Number(m[1])-1));show()</script></html>'''
 (OUT/'review.html').write_text(page)
 with zipfile.ZipFile(pptx) as archive:
  assert archive.testzip() is None
  videos=[p for p in archive.namelist() if p.startswith('ppt/media/') and p.endswith('.mp4')]
  assert {hashlib.sha256(archive.read(p)).hexdigest() for p in videos}=={sha(OUT/m['file']) for m in MOVIES}
 reopened=Presentation(pptx);assert len(reopened.slides)==28
 for i,s in enumerate(reopened.slides):
  assert s.notes_slide.notes_text_frame.text.strip()
  for shape in s.shapes:
   assert shape.left>=0 and shape.top>=0 and shape.left+shape.width<=reopened.slide_width+Inches(.015) and shape.top+shape.height<=reopened.slide_height+Inches(.015),(i,shape.name)
 for s in list(reopened.slides)[-2:]:assert not any(shape.shape_type==16 for shape in s.shapes)
 # Every visible number in primary tables is generated from authoritative JSON.
 assert len(MOVIES)==19 and len(videos)==19
 validation=dict(status='passed_package_checks',slides=28,main=20,appendix=6,reserved_blank_last=2,movie_shapes=len(MOVIES),unique_embedded_mp4=len(videos),all_media_decoded=True,all_embedded_media_hashes_match=True,pptx_reopen=True,bounds=True,notes='English notes on every slide',tables='Plain numeric values; no heatmaps',native_Office_playback='Not tested; PowerPoint unavailable on PACE',pdf='Static Pillow layout preview, not native Office rendering',pptx_bytes=pptx.stat().st_size,builder_sha256=sha(__file__),query_frames_and_point_ids_match=True,query_coordinates_equal_at_float32_precision=True,query_coordinate_storage_deltas_pixels=QUERY_DELTAS,source_hashes=SOURCES)
 write(OUT/'validation.json',validation);write(DOC/'validation.json',validation)
 (DOC/'README.md').write_text('# Weekly Progress — English Deck\n\n- [Editable PPTX](../../../results/weekly_progress_20261027_v1/Weekly_Progress_EN.pptx)\n- [Static PDF preview](../../../results/weekly_progress_20261027_v1/Weekly_Progress_Static_Preview.pdf)\n- [Video presentation](../../../results/weekly_progress_20261027_v1/review.html)\n- [Contact sheet](../../../results/weekly_progress_20261027_v1/contact_sheet.jpg)\n- [English speaker notes](SPEAKER_NOTES_EN.md)\n\n28slides:20main,6technicalappendix,2blankpersonalweb-demo pages last. Plain numeric tables.19H264movies are embedded in PPTX; click to play in desktop PowerPoint. HTML keeps the same movies and notes. PDF is a static layout preview, not an Office-rendered export. Native PowerPoint playback cannot be tested on PACE; package integrity, movie hashes, full frame decoding, bounds and notes are checked.\n\nEvidence is frozen to completed reports; no ongoing pretrained adaptation/natural-development results are presented. Re-rendered GT overlays use immutable saved predictions and only actual labelled frames, with no GT or prediction interpolation. All input/output provenance is in validation.json and media_manifest.json. Build: `.venv/bin/python scripts/build_weekly_progress.py`. Historical decks are unchanged.\n')
 print(json.dumps({k:v for k,v in validation.items() if k!='source_hashes'},indent=2),flush=True)


def main():
 for p in [OUT,ASSETS,PREV,DOC]:p.mkdir(parents=True,exist_ok=True)
 h.prs=Presentation();h.prs.slide_width=Inches(13.333333);h.prs.slide_height=Inches(7.5);h.prs.core_properties.title='Tracking Under Occlusion — Weekly Progress';h.prs.core_properties.author='Deformable Object Tracking';h.prs.core_properties.subject='Six-video tracking audit and IWS diagnostics';h.slides=[];h.media=[];h.all_text=[];h.S=120;h.INK=INK;h.MUTED=MUTED;h.ASSETS=ASSETS
 source(Path(h.__file__));build();save()

if __name__=='__main__':main()
