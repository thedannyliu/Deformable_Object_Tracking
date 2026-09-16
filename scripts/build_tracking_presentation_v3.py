"""Concise English audit deck: 4 core slides, 1 analysis, 10 video slides.

Layout follows the user-provided World Models x Tracking Review (white, Arial,
large dark headings, restrained teal). All tables come from the scored manifest.
"""
import hashlib,json,math,zipfile
from pathlib import Path
import av,numpy as np
from PIL import Image,ImageDraw
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.enum.shapes import MSO_SHAPE,MSO_CONNECTOR
from pptx.dml.color import RGBColor
from lxml import etree
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import build_tracking_presentation as h

ROOT=h.ROOT;DEST=ROOT/'results/presentation_v3';ASSETS=DEST/'assets';PREV=DEST/'previews'
REPORT=json.loads((ROOT/'results/common_metrics.json').read_text())
CLIPS=list(REPORT['clips']);assert len(CLIPS)==6
METHODS={m['id']:m for m in REPORT['methods']}
ORDER=['vggt_tapip3d_progressive','vggt_tapip3d_continuous','cotracker3_online','bootstapir','alltracker','uniform_support','dino_support']
NAMES={'vggt_tapip3d_progressive':'VGGT + TAPIP3D (progressive)',
       'vggt_tapip3d_continuous':'VGGT + TAPIP3D (continuous)',
       'cotracker3_online':'CoTracker3 online','bootstapir':'BootsTAPIR','alltracker':'AllTracker','dino_support':'DINO support + TAPIP3D prog.','uniform_support':'Uniform support + TAPIP3D prog.'}
LABELS=['ALOHA towel','Shirt folding','Table wiping','Yellow block','Patterned tray','Rubik cube']
GROUPS={'Deformable':CLIPS[:3],'Rigid controls':CLIPS[3:]}
DINO=json.loads((ROOT/'results/dino_audit.json').read_text())
INK='192738';MUTED='647582';TEAL='00858A';WHITE='FFFFFF';PALE='F0F5F6';GRAY='DCE3E7'
S=h.S
txt=h.txt;box=h.box;picture=h.picture;note=h.note
for p in [DEST,ASSETS,PREV]:p.mkdir(parents=True,exist_ok=True)
h.ASSETS=ASSETS
h.prs.core_properties.title='Tracking Audit | Six Clips'
h.prs.core_properties.subject='Fixed-query evaluation methods, results, and GT overlays'

def new(title,subtitle='',footer='Tracking audit · 6 dev clips · 07 Sep 2026'):
    h.slide=h.prs.slides.add_slide(h.prs.slide_layouts[6])
    h.canvas=Image.new('RGB',(round(h.SW*S),round(h.SH*S)),h.rgb(WHITE));h.draw=ImageDraw.Draw(h.canvas)
    h.slide.background.fill.solid();h.slide.background.fill.fore_color.rgb=RGBColor.from_string(WHITE)
    h.slides.append(h.canvas);h.all_text.append([])
    txt(title,.62,.38,12.1,.72,size=34,bold=True,color=INK)
    if subtitle:txt(subtitle,.64,1.13,12.05,.55,size=17,color=MUTED)
    txt(footer,.64,7.12,11.4,.22,size=10,color=MUTED)
    txt(f'{len(h.slides):02d}',12.2,7.08,.48,.3,size=13,bold=True,color=TEAL)

def line(x1,y1,x2,y2,color=GRAY,width=1.2):
    s=h.slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT,Inches(x1),Inches(y1),Inches(x2),Inches(y2))
    s.line.color.rgb=RGBColor.from_string(color);s.line.width=Pt(width)
    h.draw.line((round(x1*S),round(y1*S),round(x2*S),round(y2*S)),fill=h.rgb(color),width=max(1,round(width*S/72)))

def ring(x,y,r,color,width=2):
    s=h.slide.shapes.add_shape(MSO_SHAPE.OVAL,Inches(x-r),Inches(y-r),Inches(2*r),Inches(2*r))
    s.fill.background();s.line.color.rgb=RGBColor.from_string(color);s.line.width=Pt(width)
    h.draw.ellipse((round((x-r)*S),round((y-r)*S),round((x+r)*S),round((y+r)*S)),outline=h.rgb(color),width=round(width*S/72))

def mark(x,y,color,hidden=False):
    d=.06
    if hidden:line(x-d,y-d,x+d,y+d,color,2.2);line(x-d,y+d,x+d,y-d,color,2.2)
    else:line(x-d,y,x+d,y,color,2.2);line(x,y-d,x,y+d,color,2.2)

def block(text,x,y,w,hgt=.63,color=PALE,size=18):
    box(x,y,w,hgt,color);txt(text,x+.13,y+.14,w-.26,hgt-.14,size=size,bold=True,color=INK)

def table(headers,rows,widths,y,row_h=.68,size=17):
    x=.68
    for value,w in zip(headers,widths):txt(value,x+.08,y,w-.16,.52,size=size,color=MUTED,bold=True);x+=w
    yy=y+.62;line(.68,yy,sum(widths)+.68,yy,GRAY)
    for i,row in enumerate(rows):
        x=.68
        if i%2==1:box(.68,yy,sum(widths),row_h,'F6F8F9')
        for j,(value,w) in enumerate(zip(row,widths)):
            txt(str(value),x+.08,yy+.17,w-.16,row_h-.17,size=size,bold=j==0,color=INK);x+=w
        yy+=row_h
    return yy

def pct(v):return f'{v*100:.1f}%'

def equation(formula,name,x,y,w,ht,fontsize=24):
    fig=plt.figure(figsize=(w,ht));fig.patch.set_facecolor('white')
    fig.text(.01,.5,formula,fontsize=fontsize,va='center',ha='left',color='#192738')
    p=ASSETS/(name+'.png');fig.savefig(p,dpi=220,facecolor='white');plt.close(fig)
    picture(p,x,y,w,ht)

def data_image(clip,run):
    pred=np.load(run/'predictions.npz');q=int(pred['queries'][0,0]);p=ASSETS/(clip+'_query.jpg')
    with av.open(str(run/'reference_overlay.mp4')) as v:
        for t,f in enumerate(v.decode(video=0)):
            if t==q:
                im=f.to_image();meta=json.loads((run/'run.json').read_text());w,ht=meta['input_wh']
                im.crop((0,0,w,ht)).save(p,quality=95);break
        else:raise ValueError('query poster missing')
    return p

def metric_slide():
    new('Metrics: location first, visibility second','Both compare predictions with human GT. Higher is better.')
    equation(r'$e=\sqrt{((x_p-x_g)\,256/W)^2+((y_p-y_g)\,256/H)^2}$','distance',.7,1.72,8.55,.42,18)
    txt('τ = 1, 2, 4, 8, 16 px',9.55,1.8,3.03,.36,size=16,color=MUTED)
    txt('Primary: δ avg',.72,2.46,5.8,.45,size=23,bold=True,color=TEAL)
    txt('Secondary: AJ',6.96,2.46,5.7,.45,size=23,bold=True,color=TEAL)
    equation(r'$\delta_{\mathrm{avg}}=\frac{1}{5}\sum_{\tau}\frac{\#\{\mathrm{visible\ GT}: e<\tau\}}{N_{\mathrm{visible\ GT}}}$','delta',.72,2.98,5.7,.83,21)
    equation(r'$\mathrm{AJ}=\frac{1}{5}\sum_{\tau}\frac{\mathrm{TP}_{\tau}}{N_{\mathrm{visible\ GT}}+\mathrm{FP}_{\tau}}$','aj',6.94,2.98,5.7,.83,23)
    txt('How often is the location close enough?\nHidden predictions still count; missing ones fail.',.74,3.9,5.8,.65,size=16)
    txt('Are the visible tracks correct?',6.96,3.85,5.67,.3,size=16)
    txt('TP: visible prediction at the correct visible point.\nFP: visible prediction that is hidden in GT or misplaced.',6.96,4.19,5.67,.57,size=14.5)
    line(.7,4.78,12.65,4.78)
    txt('Example: A and B are visible in GT; C is hidden.',.74,4.99,11.9,.35,size=17,bold=True)
    green='109A58';pink='BE329A';hidden='7B8590'
    ring(1.2,5.75,.07,green);ring(1.2,5.75,.24,GRAY,1);mark(1.38,5.75,pink)
    ring(3.33,5.75,.07,green);ring(3.33,5.75,.24,GRAY,1);mark(3.93,5.75,hidden,True)
    mark(5.62,5.75,pink)
    txt('A: e = 3',.77,6.1,1.64,.3,size=15)
    txt('B: e = 10',2.97,6.1,1.68,.3,size=15)
    txt('C: false visible',4.92,6.1,1.8,.3,size=14)
    txt('○ GT  |  + predicted visible  |  × predicted hidden',.74,6.56,6.1,.27,size=12,color=MUTED)
    txt('At τ = 4:  PCK = 1/2 = 50%',7.07,5.58,5.32,.35,size=18,bold=True)
    txt('AJ component = 1/(2+1) = 33.3%',7.07,6.08,5.32,.35,size=18,bold=True)
    txt('Average across all 5 τ:  δ = 40%, AJ = 20%.',7.07,6.57,5.32,.28,size=14,color=TEAL,bold=True)
    note('e is the 2D Euclidean error after separately scaling x by 256/W and y by 256/H. N_visible_GT counts visible, position-labelled samples after query initialization, independent of predicted visibility. Ambiguous and unlabelled samples excluded. Strict e<tau. A: GT visible, pred visible, error3; B: GT visible, pred hidden, error10; C: GT hidden, pred visible, no GT position. PCK=[0,0,.5,.5,1], J=[0,0,1/3,1/3,1/3]. Means=.4,.2. Faint circles illustrate tau4 around GT A and B. No GT location is invented for hidden C. Code: scripts/metrics.py, sparse-tapvid-first-v1, official TAP-Vid formula parity tested. Main comparison averages per-clip scores equally, not sample pooling.')


def chart():
 fig,ax=plt.subplots(figsize=(12,3.7));vals=np.array([[100*METHODS[mid]['per_clip'][c]['delta_avg'] for c in CLIPS] for mid in ORDER])
 im=ax.imshow(vals,vmin=0,vmax=100,cmap='YlGnBu',aspect='auto');ax.set_xticks(range(6),LABELS,fontsize=10);ax.set_yticks(range(len(ORDER)),[NAMES[m] for m in ORDER],fontsize=10)
 for i in range(len(ORDER)):
  for j in range(6):ax.text(j,i,f'{vals[i,j]:.1f}',ha='center',va='center',color='white' if vals[i,j]>55 else '#192738',fontsize=11)
 ax.axvline(2.5,color='white',lw=3);fig.colorbar(im,ax=ax,label='δ avg (%)');fig.tight_layout();p=ASSETS/'six_clip_heatmap.png';fig.savefig(p,dpi=200);plt.close(fig);return p

def build():
 assert all(METHODS[mid]['macro'] is not None for mid in ORDER)
 new('Tracking audit: isolate what changes','Six videos, fixed human GT, and a separate DINOv2 selection experiment.')
 txt('Paper: TraceExtract',.7,1.93,11.8,.38,size=22,bold=True,color=TEAL)
 for x,label in zip([.7,3.75,6.8,9.85],['RGB video','DINOv2 queries','VGGT geometry','TAPIP3D 3D tracks']):block(label,x,2.45,2.7,size=16)
 for x in [3.43,6.48,9.53]:txt('→',x,2.61,.3,.4,size=18)
 txt('Paired tracking comparison',.7,3.48,11.8,.4,size=22,bold=True,color=TEAL)
 block('Same RGB + human queries',.7,4.08,3.3,.85,size=17)
 block('5 baselines + 2 support ablations',4.43,4.08,4.22,.85,size=16)
 block('Same 2D GT / δ avg / AJ',9.09,4.08,3.5,.85,size=16)
 txt('→',4.05,4.33,.3,.4,size=20);txt('→',8.71,4.33,.3,.4,size=20)
 txt('DINO support: add 64 automatic points, keep human probes unchanged, score only those probes. Compare with 64 uniform support points.',.73,5.52,11.85,.75,size=18)
 txt('Official TraceExtract is not released. Our DINO branch is a documented paper-inspired adaptation.',.73,6.54,11.85,.35,size=14,color=MUTED)
 note('Official status verified 2026-09-07: https://github.com/Yoonkyo/mu0/blob/main/docs/release/TRAINING.md. Paper Appendix A.1. Automatic-only extraction is a separate qualitative branch; fixed-human-probe scores measure support/joint-inference changes, not automatic-query accuracy. This audits retrospective label extraction, not mu0 future forecasting. Geometry uses full RGB, all trackers share exact inputs and queries within clip. No later GT resets.')
 new('Data: three deformable + three rigid controls','Single-annotator sparse material-point reference. Query frames and source frames are preserved.')
 for i,(c,label) in enumerate(zip(CLIPS,LABELS)):
  x=.7+(i%3)*4.18;y=1.95+(i//3)*2.4;run=ROOT/METHODS['alltracker']['details'][c]['run'];m=METHODS['alltracker']['per_clip'][c];p=np.load(run/'predictions.npz');meta=json.load(open(run/'run.json'))
  txt(label,x,y,3.95,.33,size=19,bold=True,color=TEAL);picture(data_image(c,run),x,y+.46,3.9,1.34)
  txt(f'{meta["frames_run"]} frames · {len(p["queries"])} points · {m["position_count"]} visible GT',x,y+1.92,3.98,.28,size=12.5)
 txt('Rigid MP4 time is container time; 15fps previews are viewing aids. Conditions are not matched across groups.',.73,6.85,11.9,.22,size=11,color=MUTED)
 note('New rigid references: block132 rows/109 visible/23 occluded, tray176/131 visible/23 occluded/22 out of frame, cube99/91 visible/8 occluded. No missing scheduled rigid labels. Old references and runs are retained unchanged. Wiping query=102, other clips query=0. Tray is approximately rigid over this manipulation. Dataset: https://droid-dataset.github.io/droid/the-droid-dataset. No 3D material-point GT.')
 metric_slide()
 new('Results: rigid and deformable scores','Equal weight per video within each group. Percentages; higher is better.')
 rows=[]
 for mid in ORDER:
  m=METHODS[mid];d=m['group_macro']['deformable'];r=m['group_macro']['rigid'];rows.append([NAMES[mid],pct(d['delta_avg']),pct(d['average_jaccard']),pct(r['delta_avg']),pct(r['average_jaccard'])])
 table(['Method','Deform. δ','Deform. AJ','Rigid δ','Rigid AJ'],rows,[4.8,1.9,1.9,1.7,1.7],1.94,row_h=.48,size=15)
 txt('Visibility: TAPIP3D ≥ .9; CoTracker3 visibility×confidence > .6; AllTracker ≥ .6;',.74,6.12,11.9,.3,size=12,color=MUTED)
 txt('BootsTAPIR (1−sigmoid(occlusion))×(1−sigmoid(distance)) > .5. No GT-tuned thresholds.',.74,6.47,11.9,.3,size=12,color=MUTED)
 note('All scores generated from results/common_metrics.json, sparse-tapvid-first-v1. DINO support is a controlled ablation, not a sixth independent tracker nor full automatic extraction accuracy. Original five settings cover all six videos; historical one-clip CoTracker offline excluded. More automatic queries change inference compute and interactions. No causal deformability or downstream ceiling claim.')
 new('Per-video results: inspect the pattern','Scores can change substantially with the scene and the material point.')
 picture(chart(),.67,1.9,12.1,4.0)
 txt('Compare the same clip first; use group averages as exploratory summaries.',.75,6.14,11.85,.45,size=21,bold=True,color=TEAL)
 txt('Object size, motion, occlusion, texture, sampling density and embodiment are not matched.',.75,6.66,11.85,.3,size=14,color=MUTED)
 new('DINOv2: selection and tracking','DINO and uniform support each add 64 points; automatic tracks have no independent human GT.')
 rows=[]
 for label,r in zip(LABELS,DINO['rows']):
  d=r['automatic_diagnostics'];cov=r['selection']['coverage_diagnostic']['fraction_within']['8'];rows.append([label,f'{r["paired_change_pp"]:+.1f} pp',f'{r["vs_uniform_change_pp"]:+.1f} pp',f'{100*cov:.0f}%',f'{d["marked_moving"]}/{d["auto_points"]}'])
 table(['Clip','Δ vs baseline','Δ vs uniform','Proximity*','Moving**'],rows,[2.8,2.5,2.5,2.1,2.1],1.94,row_h=.52,size=15)
 txt('* Human landmarks with an auto query <8 px@256 away; not object-mask coverage or trajectory accuracy.',.73,6.03,11.9,.45,size=12.5,color=MUTED)
 txt('** Model-derived motion filter, not correctness. Common-frame sampling differs from paper high-visibility sampling.',.73,6.54,11.9,.38,size=12.5,color=MUTED)
 note('Exact protocol and deviations: results/dino_audit.json and per-clip selection.json. DINO ViT-B/14, 518-wide aspect-preserved input; K12 spherical kmeans, minimum2 per cluster, N64, coverage allocation, farthest-point sampling, cosine/IoU Hungarian matching. Later-frame cluster propagation is diagnostic; initial queries selected only at common time, with no task-object mask or per-chunk replenishment. No GT nearest-track assignment. Motion criterion uses reference-camera diameter >40 working-image pixels with 0.1*uncalibrated depth; no claim of calibrated metric units.')
 new('Findings and next experiments','A label-quality audit, with limitations that determine the next experiment.')
 d=METHODS['vggt_tapip3d_progressive']['group_macro']['deformable']['delta_avg']*100;r=METHODS['vggt_tapip3d_progressive']['group_macro']['rigid']['delta_avg']*100
 txt(f'VGGT + TAPIP3D progressive: {d:.1f}% deformable vs {r:.1f}% rigid δ avg.',.74,2.08,11.8,.6,size=23,bold=True,color=TEAL)
 txt('1. Adjudicate difficult GT points, especially occlusion and material identity.',.78,3.08,11.65,.65,size=21)
 txt('2. Match rigid/cloth clips for object size, motion, viewpoint and occlusion.',.78,4.04,11.65,.65,size=21)
 txt('3. Annotate a blinded sample of the automatic DINO queries to measure their true accuracy.',.78,5.0,11.65,.85,size=21)
 txt('A downstream ceiling claim requires an intervention on supervision quality; 2D projections do not validate depth.',.78,6.26,11.65,.58,size=15,color=MUTED)
 for group,clips in GROUPS.items():
  for mid in ORDER:videos(mid,group,clips)
 for group,clips in GROUPS.items():auto_videos(group,clips)

def videos(mid,group,clips):
 new(f'{group}: {NAMES[mid]}','GT review · annotated frames at 2fps · click videos in desktop PowerPoint Slide Show.')
 for i,c in enumerate(clips):
  x=.68+i*4.18;m=METHODS[mid]['per_clip'][c];run=ROOT/METHODS[mid]['details'][c]['run'];txt(LABELS[CLIPS.index(c)],x,1.95,3.94,.38,size=21,bold=True)
  poster,t=h.poster(run);h.movie(run/'reference_labeled_overlay.mp4',poster,x,2.57,3.93,3.58);txt(f'δ {pct(m["delta_avg"])}   AJ {pct(m["average_jaccard"])}',x,6.37,3.94,.35,size=17,bold=True,color=TEAL)
 note(json.dumps({'method':mid,'group':group,'runs':{c:METHODS[mid]['details'][c] for c in clips},'legend':'Green GT ring; pink predicted-visible cross; gray hidden cross. No GT interpolation. Full-frame source-rate overlays remain in each run/reference_overlay.mp4.'},indent=2))

def auto_videos(group,clips):
 new(f'{group}: DINO automatic tracking','Colored auto points and green human references are different points; no automatic-point GT score.')
 for i,c in enumerate(clips):
  x=.68+i*4.18;r=next(r for r in DINO['rows'] if r['clip_id']==c);run=ROOT/r['run']['automatic_run'];path=run/'automatic_overlay_15fps.mp4';po=ASSETS/(c+'_auto_poster.jpg')
  with av.open(str(path)) as v:
   for t,f in enumerate(v.decode(video=0)):
    if t==r['selection']['query_frame']:f.to_image().save(po,quality=92);break
  txt(LABELS[CLIPS.index(c)],x,1.95,3.94,.38,size=21,bold=True);h.movie(path,po,x,2.57,3.93,3.58);txt('15fps review · no point correspondence',x,6.37,3.94,.35,size=13,color=MUTED)
 note('Paper-inspired automatic extraction, not official TraceExtract. Filled colored dots are model-marked moving; outlined colored dots are other auto points. Human GT is shown only on annotated frames without interpolation. Selection and motion status are not accuracy.')

def save():
 out=DEST/'Trackers_Audit_EN_6clips.pptx';h.prs.save(out)
 for i,im in enumerate(h.slides,1):im.save(PREV/f'slide_{i:02d}.jpg',quality=92)
 h.slides[0].save(DEST/'Trackers_Audit_EN_6clips_Preview.pdf',save_all=True,append_images=h.slides[1:],resolution=S)
 sheet=Image.new('RGB',(1600,253*math.ceil(len(h.slides)/4)),'#e7ecee');draw=ImageDraw.Draw(sheet)
 for i,im in enumerate(h.slides):
  x=i%4*400;y=i//4*253;sheet.paste(im.resize((400,225)),(x,y));draw.text((x+8,y+231),f'Slide {i+1:02d}',fill='black')
 sheet.save(DEST/'slide_contact_sheet.jpg',quality=94);(DEST/'slide_text_EN.md').write_text('\n\n'.join(f'## Slide {i+1}\n\n'+'\n\n'.join(t) for i,t in enumerate(h.all_text)));(DEST/'embedded_media_manifest.json').write_text(json.dumps(h.media,indent=2))
 ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main'}
 with zipfile.ZipFile(out) as z:
  assert z.testzip() is None;names=[n for n in z.namelist() if n.startswith('ppt/media/') and n.endswith('.mp4')];assert len(names)==48==len(h.media);assert {hashlib.sha256(z.read(n)).hexdigest() for n in names}=={m['sha256'] for m in h.media}
  for i in range(1,len(h.slides)+1):
   xml=etree.fromstring(z.read(f'ppt/slides/slide{i}.xml'));rels=etree.fromstring(z.read(f'ppt/slides/_rels/slide{i}.xml.rels'));count=len(xml.findall('.//a:videoFile',ns));internal=[r for r in rels if r.get('Type','').endswith('/video')];assert count==len(internal) and all(r.get('TargetMode')!='External' for r in internal);assert len(xml.findall('.//p:timing',ns))==(1 if count else 0)
   for t in xml.findall('.//a:t',ns):assert not any('\u4e00'<=c<='\u9fff' for c in (t.text or ''))
 assert len(Presentation(out).slides)==23
 val={'slides':23,'core_slides':7,'video_slides':16,'embedded_mp4':48,'media_hash_match':True,'internal_video_links':True,'english_text':True,'pptx_reopen':True,'zip_integrity':True,'bytes':out.stat().st_size,'native_powerpoint_rendering':'unavailable; PDF is layout preview, playback requires desktop PowerPoint'}
 (DEST/'presentation_validation.json').write_text(json.dumps(val,indent=2));(DEST/'README.txt').write_text('English six-clip audit: 7 core slides + 14 same-GT video slides + 2 automatic DINO video slides.\n48 embedded MP4s. Static PDF comes from the same layout specification, not native Office rendering.\nDINO branch is paper-inspired; fixed-human-probe scores are a support ablation.\nOld decks retained in presentation and presentation_v2.\n');print(json.dumps(val,indent=2));print(out)
if __name__=='__main__':build();save()
