"""Build an English, editable PowerPoint with all scored overlays embedded.

Static PDF/previews are generated from the same layout specification; they are
not screenshots rendered by PowerPoint. No model inference or GT edits occur.
"""
import hashlib,json,math,textwrap,zipfile
from pathlib import Path
import av
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from pptx import Presentation
from pptx.util import Inches,Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'results/presentation';ASSETS=DEST/'assets';PREV=DEST/'previews'
ARCHIVED_REPORT=ROOT/'results/comparison_20260905_2clips/common_metrics.json'
REPORT=json.loads((ARCHIVED_REPORT if ARCHIVED_REPORT.exists() else ROOT/'results/common_metrics.json').read_text())
METHODS={m['id']:m for m in REPORT['methods']}
ORDER=['bootstapir','alltracker','cotracker3_online','vggt_tapip3d_continuous','vggt_tapip3d_progressive']
CLIPS=list(REPORT['clips'])
SHORT={'bootstapir':'BootsTAPIR','alltracker':'AllTracker','cotracker3_online':'CoTracker3 online',
       'vggt_tapip3d_continuous':'VGGT + TAPIP3D / continuous','vggt_tapip3d_progressive':'VGGT + TAPIP3D / progressive',
       'cotracker3_offline':'CoTracker3 offline'}
BG='F4F7FA';INK='102439';MUTED='516577';TEAL='087F83';BLUE='2563B0';WHITE='FFFFFF';LIGHT='E3ECF2'
S=120;SW=13.333333;SH=7.5
FONT='/usr/share/fonts/liberation-sans/LiberationSans-Regular.ttf'
BOLD='/usr/share/fonts/liberation-sans/LiberationSans-Bold.ttf'
prs=Presentation();prs.slide_width=Inches(SW);prs.slide_height=Inches(SH)
prs.core_properties.title='Mu0 Tracking Audit | Methods, Results & Embedded Overlays'
prs.core_properties.subject='Fixed-query deformable-object tracking audit on two dev videos'
prs.core_properties.author='Mu0 Tracking Audit Project'
prs.core_properties.keywords='mu0, TAPIP3D, VGGT, tracking, cloth, sparse GT, TAP-Vid'
slides=[];media=[];all_text=[]

def rgb(h):return tuple(bytes.fromhex(h))
def box(x,y,w,h,fill=WHITE,line=None,radius=False):
    shape=slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if radius else MSO_SHAPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h))
    shape.fill.solid();shape.fill.fore_color.rgb=RGBColor.from_string(fill)
    if line:shape.line.color.rgb=RGBColor.from_string(line)
    else:shape.line.fill.background()
    draw.rectangle([int(x*S),int(y*S),int((x+w)*S),int((y+h)*S)],fill=rgb(fill))
    return shape

def txt(text,x,y,w,h,size=20,color=INK,bold=False):
    font=ImageFont.truetype(BOLD if bold else FONT,round(size*S/72))
    lines=[]
    for paragraph in str(text).split('\n'):
        words=paragraph.split();current=''
        for word in words:
            proposed=(current+' '+word).strip()
            if draw.textlength(proposed,font=font)>w*S and current:lines.append(current);current=word
            else:current=proposed
        lines.append(current)
    leading=size*S/72*1.18
    assert len(lines)*leading<=h*S+3,(len(slides),text,h,len(lines)*leading/S)
    shape=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h))
    tf=shape.text_frame;tf.clear();tf.word_wrap=False
    tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
    for i,line in enumerate(lines):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.text=line
        p.font.name='Arial';p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color)
        p.space_after=Pt(0);p.space_before=Pt(0);p.line_spacing=Pt(size*1.18)
        draw.text((round(x*S),round(y*S+i*leading)),line,font=font,fill=rgb(color),anchor='lt')
    all_text[-1].append(str(text));return shape

def picture(path,x,y,w,h):
    im=Image.open(path).convert('RGB');ratio=min(w/im.width,h/im.height);iw=im.width*ratio;ih=im.height*ratio
    xx=x+(w-iw)/2;yy=y+(h-ih)/2
    slide.shapes.add_picture(str(path),Inches(xx),Inches(yy),width=Inches(iw),height=Inches(ih))
    canvas.paste(im.resize((round(iw*S),round(ih*S)),Image.Resampling.LANCZOS),(round(xx*S),round(yy*S)))
    return xx,yy,iw,ih

def new(title,section='METHODS',subtitle=None,dark=False):
    global slide,canvas,draw
    slide=prs.slides.add_slide(prs.slide_layouts[6]);canvas=Image.new('RGB',(round(SW*S),round(SH*S)),rgb(INK if dark else BG));draw=ImageDraw.Draw(canvas)
    slide.background.fill.solid();slide.background.fill.fore_color.rgb=RGBColor.from_string(INK if dark else BG)
    slides.append(canvas);all_text.append([])
    txt('MU0 TRACKING AUDIT  /  '+section,.5,.25,12,.25,size=10,bold=True,color='61D2C6' if dark else TEAL)
    txt(title,.5,.78,12.3,.95,size=29,bold=True,color=WHITE if dark else INK)
    if subtitle:txt(subtitle,.52,1.62,12.25,.65,size=16,color='BED0DF' if dark else MUTED)
    txt('PACE-ICE  |  05 SEP 2026  |  Two-video dev audit',.5,7.15,10,.2,size=9,color='A7BECD' if dark else MUTED)
    txt(f'{len(slides):02d}',12.35,7.12,.48,.25,size=11,color='A7BECD' if dark else MUTED)
    return slide

def note(text):slide.notes_slide.notes_text_frame.text=text
def card(title,body,x,y,w=5.9,h=1.5):
    box(x,y,w,h);box(x,y,.06,h,TEAL)
    txt(title,x+.2,y+.15,w-.4,.4,size=20,bold=True)
    txt(body,x+.2,y+.64,w-.4,h-.73,size=17,color=MUTED)

def table(headers,rows,widths,y=2.2,row_h=.55,size=16):
    x=.52;header_h=.68
    for head,w in zip(headers,widths):
        box(x,y,w,header_h,INK);txt(head,x+.11,y+.1,w-.22,header_h-.12,size=size-1,color=WHITE,bold=True);x+=w
    for j,row in enumerate(rows):
        x=.52;yy=y+header_h+j*row_h
        for k,(value,w) in enumerate(zip(row,widths)):
            box(x,yy,w,row_h,WHITE if j%2==0 else LIGHT)
            txt(str(value),x+.11,yy+.12,w-.22,row_h-.12,size=size,bold=k==0);x+=w

def pct(v):return f'{100*v:.2f}%'
def poster(run):
    manifest=json.loads((run/'overlay_manifest.json').read_text());t=manifest['labeled_source_frames'][1]
    path=ASSETS/(run.name+'_poster.jpg')
    with av.open(str(run/'reference_overlay.mp4')) as c:
        for i,f in enumerate(c.decode(video=0)):
            if i==t:f.to_image().save(path,quality=94);break
        else:raise ValueError('Poster frame not found')
    return path,t

def movie(path,poster_path,x,y,w,h):
    im=Image.open(poster_path);scale=min(w/im.width,h/im.height);iw,ih=im.width*scale,im.height*scale
    xx=x+(w-iw)/2;yy=y+(h-ih)/2
    shape=slide.shapes.add_movie(str(path),Inches(xx),Inches(yy),Inches(iw),Inches(ih),poster_frame_image=str(poster_path),mime_type='video/mp4')
    canvas.paste(im.convert('RGB').resize((round(iw*S),round(ih*S)),Image.Resampling.LANCZOS),(round(xx*S),round(yy*S)))
    # The real slide uses PowerPoint's native click-to-play movie controls.
    media.append({'slide':len(slides),'source':str(path.relative_to(ROOT)),'bytes':path.stat().st_size,'sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'shape_id':shape.shape_id})

def build():
    new('Deformable-object tracking:\nhow reliable is the supervision?',section='RESEARCH BRIEF',dark=True)
    txt('Methods, results and embedded GT + prediction videos',.55,2.15,11.8,.65,size=25,color=WHITE)
    txt('VGGT + TAPIP3D  /  CoTracker3  /  BootsTAPIR  /  AllTracker',.55,3.0,11.8,.55,size=20,color='61D2C6')
    txt('2 annotated clips     5 paired configurations     22 embedded overlays',.55,4.05,11.7,.65,size=23,color=WHITE,bold=True)
    txt('Fixed human queries • Sparse 2D reference v0 • Equal video weighting',.55,5.15,11.8,.6,size=20,color='BED0DF')
    note('Prepared from frozen local run artifacts. Includes 10 paired runs and one historical CoTracker3 offline run. This is not a full official mu0 reproduction or a downstream ceiling experiment.')

    new('The question and the experiment we can answer',subtitle='Research hypothesis: inaccurate material-point supervision may limit mu0 learning.')
    card('Mu0 pipeline of interest','DINOv2 query selection → VGGT geometry → TAPIP3D tracking',.52,2.45,12.25,1.22)
    card('This controlled audit','Replace query selection with the same frozen human queries. Compare 2D tracks against the same reference.',.52,3.95,5.95,2.1)
    card('What remains untested','DINOv2 selection quality, metric 3D accuracy and the effect of tracking supervision on downstream training.',6.77,3.95,6,2.1)
    note('Mu0 project: https://mu0-wm.github.io/ ; pipeline reconstruction and limitations: docs/VGGT_TAPIP3D_Run_zh.md. VGGT depth is inferred from the same RGB, not extra ground-truth sensor input.')

    new('Two clips, frozen queries and sparse human GT',subtitle='Full input sequences are preserved. ALOHA is robot footage; YouTube cloth shows a human folding a shirt.')
    table(['Property','ALOHA: 5–10 s','YouTube cloth'],[
        ['Frames / FPS','250 / 50','761 / 30'],['Working resolution','640 × 480','960 × 540'],
        ['Frame-zero queries','4 material points','6 material points'],['Visible position samples','79','642'],
        ['Visibility samples','99','731'],['Ambiguous samples (excluded)','1','31']], [4.25,4,4],y=2.2,row_h=.55,size=17)
    txt('GT v0: one annotator; material identity has not been independently adjudicated.',.65,6.55,12,.38,size=17,color=TEAL,bold=True)
    note('Input/reference/query paths and protocol IDs are in results/tracker_comparison_jobs.json. Reference files are unchanged. YouTube source is not robot-action-labelled data.')

    new('Fairness comes from shared inputs and denominators',subtitle='Compare complete RGB-to-track systems under a fixed extraction task.')
    card('Identical evaluation inputs','Same frames, material IDs, floating-point initial queries and immutable GT.',.52,2.35,5.95,1.75)
    card('No later GT initialization','No resetting at occlusion or chunk boundaries from subsequent human labels.',6.77,2.35,6,1.75)
    card('Native model configurations','Record resolution, checkpoint, support points, precision and temporal access.',.52,4.35,5.95,1.75)
    card('Complete pairs only','Score each clip first, then give the two clips equal weight. Missing clips receive no aggregate.',6.77,4.35,6,1.75)
    note('This is not an architecture-controlled or equal-compute comparison. Offline extraction allows future information, but methods use it differently. Include VGGT geometry estimation when comparing total system cost.')

    new('Primary metric: average PCK, independent of confidence',subtitle='Normalize coordinates to a 256 × 256 grid before measuring position error.')
    box(.52,2.35,12.25,1.38,INK)
    txt('e = sqrt[ ((xpred − xGT) × 256/W)² + ((ypred − yGT) × 256/H)² ]',.8,2.6,11.7,.6,size=24,color=WHITE)
    txt('PCK at τ = fraction of visible, position-labelled GT samples with e < τ',.65,4.05,12,.55,size=22,bold=True)
    txt('δ avg = mean PCK over τ = 1, 2, 4, 8 and 16 pixels',.65,4.8,12,.55,size=24,color=TEAL,bold=True)
    txt('GT defines the denominator. Predicted-invisible points still count.\nMissing / non-finite coordinates fail every PCK threshold.',.65,5.65,11.9,.9,size=20)
    txt('Score after the query frame only. Exclude ambiguous / unlabelled samples. Never interpolate GT.',.65,6.75,12,.25,size=12,color=MUTED)
    note('Implemented in scripts/metrics.py, protocol sparse-tapvid-first-v1. Strict < thresholds. Only t > query frame. Visible GT must have both position and visibility labels. No interpolation of sparse human labels. Formula parity tested against official TAP-Vid compute_tapvid_metrics.')

    new('Secondary metric: AJ combines location and visibility',subtitle='Average Jaccard rewards correct, visible predictions and penalizes false positives.')
    box(.52,2.35,12.25,1.0,INK)
    txt('Jaccard at τ = TPτ / (number of visible GT samples + FPτ)',.78,2.63,11.8,.45,size=24,color=WHITE)
    card('True positive','GT visible + model visible + position error below τ.',.52,3.65,5.95,1.45)
    card('False positive','Model visible, but GT invisible or the predicted position is wrong.',6.77,3.65,6,1.45)
    txt('AJ = mean Jaccard across the same five thresholds.',.65,5.42,11.8,.45,size=23,color=TEAL,bold=True)
    txt('Also report visibility recall, false-visible rate, OA, missing rate and EPE / P90.',.65,6.12,11.8,.6,size=19)
    note('AJ evaluation mask includes explicitly invisible GT and visible GT with labelled positions. Ambiguous/unlabelled samples and query frames are excluded. Predicted-visible but incorrect locations are false positives even when GT is visible. EPE/P90 use finite predictions only; always read them alongside missing rate. Raw model confidence is not accuracy.')

    new('Preserve each model’s official visibility decision rule',subtitle='A shared numerical confidence threshold would not have a shared meaning.')
    table(['Method','Visible when','Internal H × W: ALOHA / cloth'],[
        ['VGGT + TAPIP3D','tracker score ≥ 0.9','384 × 512 / 288 × 512'],
        ['CoTracker3 online','visibility × confidence > 0.6','384 × 512 / 384 × 512'],
        ['BootsTAPIR','(1−sigmoid(o)) × (1−sigmoid(d)) > 0.5','256 × 256 / 256 × 256'],
        ['AllTracker','visibility × confidence ≥ 0.6','384 × 512 / 288 × 512']], [3.1,4.8,4.35],y=2.35,row_h=.68,size=15)
    txt('Freeze thresholds; do not optimize them on these two evaluation clips.',.65,6.15,12,.65,size=20,color=TEAL,bold=True)
    note('BootsTAPIR o = occlusion logit, d = expected-distance logit. VGGT resolution is separate from the tracker resolution shown. Online CoTracker and AllTracker use official sliding windows; BootsTAPIR receives the complete sequence. AllTracker uses bilinear dense correspondence sampling at the exact subpixel query. TAP raster pixel-center conversion is tested.')

    new('Paired results: model strengths depend on the clip',section='RESULTS',subtitle='Higher is better. All numbers are recomputed with the same local GT scorer.')
    rows=[]
    for mid in ORDER:
        m=METHODS[mid];rows.append([SHORT[mid],pct(m['per_clip'][CLIPS[0]]['delta_avg']),pct(m['per_clip'][CLIPS[1]]['delta_avg']),pct(m['macro']['delta_avg']),pct(m['macro']['average_jaccard'])])
    table(['Method','ALOHA δ','cloth δ','Mean δ','Mean AJ'],rows,[4.65,1.9,1.9,1.9,1.9],y=2.3,row_h=.57,size=17)
    txt('BootsTAPIR: highest mean δ.     AllTracker: highest mean AJ.',.65,6.12,12,.55,size=22,bold=True,color=TEAL)
    note('Source: results/common_metrics.json and common_metrics.csv. Means are arithmetic means of the two per-video scores, not pooled sample counts. Only complete pairs appear. CoTracker3 offline historical ALOHA-only run is shown separately in the video appendix.')

    new('The PCK curves show which error scales improve',section='RESULTS',subtitle='Five frozen thresholds; per-video scores and their equal-weight mean.')
    picture(ROOT/'results/common_pck.png',.5,2.3,12.3,3.9)
    txt('Inspect the full curve: the winner at a tight threshold need not win at a looser one.',.65,6.35,12,.55,size=18,color=MUTED)
    note('Chart generated directly from results/common_metrics.json; native full-frame 256 × 256 coordinate normalization. Letterboxing is retained consistently. PCK differences near 1 px can be sensitive to human localization uncertainty.')

    new('Visibility changes the usefulness of the tracks',section='RESULTS',subtitle='Equal video weighting. Visibility recall is not the same as position accuracy.')
    rows=[]
    for mid in ORDER:
        m=METHODS[mid]['macro'];rows.append([SHORT[mid],pct(m['pred_visible_recall']),pct(m['false_visible_rate']),pct(m['missing_rate'])])
    table(['Method','Visible recall ↑','False-visible rate ↓','Missing coords ↓'],rows,[4.65,2.5,2.6,2.5],y=2.3,row_h=.57,size=16)
    txt('All methods output finite coordinates here; finite coordinates can still drift badly.',.65,6.2,12,.55,size=19,color=TEAL,bold=True)
    note('False-visible rate is P(predicted visible | GT invisible). Visible recall is P(predicted visible | GT visible). Missing coordinates are non-finite positions on the GT-visible evaluation set. OA and finite-only EPE/P90 are retained in the machine-readable report; neither alone is used for ranking.')

    new('What the results support—and what remains open',section='INTERPRETATION')
    card('Tracking quality can improve','Alternative RGB trackers score higher than the current VGGT + TAPIP3D configurations on these two clips.',.52,2.25,5.95,2.0)
    card('Chunking deserves an ablation','Continuous TAPIP3D improves over progressive here. Shared geometry does not isolate every source of error.',6.77,2.25,6,2.0)
    card('The scope is a small dev audit','Two videos, one annotator and sparse 2D GT do not establish a general cloth-tracking ranking.',.52,4.52,5.95,1.98)
    card('The downstream ceiling is untested','To test causality, intervene on supervision while holding data, coverage and training compute fixed.',6.77,4.52,6,1.98)
    note('Do not attribute all observed error to TAPIP3D alone: estimated geometry, projection, external chunk initialization and tracker behavior all contribute. This controlled audit does not include DINOv2 automatic query selection or metric 3D GT.')

    new('Video review: two embedded views for every run',section='VIDEO GUIDE',subtitle='Open the PPTX in desktop PowerPoint, enter Slide Show, then click a video to play.')
    card('Left: full sequence','Original frame rate and complete clip. GT appears only at actually annotated frames.',.52,2.35,5.95,1.8)
    card('Right: labelled-frame review','Only GT samples plus initialization, at 2 fps. This is an inspection slideshow, not physical timing.',6.77,2.35,6,1.8)
    txt('Green ring = human GT / query\nPink + = model predicts visible\nGray × = model predicts invisible',.75,4.55,11.5,1.3,size=23,bold=True)
    txt('Videos are embedded in the file. Static PDF previews cannot play video.',.75,6.3,11.5,.45,size=18,color=MUTED)
    note('All 22 scored GT overlays are embedded as video/mp4, not external links. Playback compatibility still depends on the presentation application. Use desktop PowerPoint for the primary playback path. Poster frames use the first annotated post-query frame, consistently across models. Original movie bytes are unchanged.')

    for clip in CLIPS:
        for mid in ORDER:
            video_slide(mid,clip)
    video_slide('cotracker3_offline',CLIPS[0],historical=True)

    new('From this audit to a test of the mu0 ceiling',section='NEXT EXPERIMENT')
    steps=[('01  Validate the reference','Blind second annotation; adjudicate material identity and occlusion; preserve v0.'),
           ('02  Expand the robot evidence','Add robot cloth manipulation clips with diverse folds, views and occlusion events.'),
           ('03  Restore DINOv2 query selection','Freeze one query manifest; annotate those exact material points for all trackers.'),
           ('04  Intervene on supervision','Hold data, coverage and compute fixed; replace or correct tracks and evaluate downstream behavior.')]
    for i,(title,body) in enumerate(steps):card(title,body,.52,2.0+i*1.13,12.25,1.01)
    note('Only steps that have actually completed are included in the reported results. Future experiments are proposals, not already executed. A calibrated multi-view/RGB-D or simulation setup is needed for material-point metric 3D GT.')

    new('Reproducibility and source map',section='APPENDIX',subtitle='All results come from saved local artifacts; no numbers are copied from model benchmark tables.')
    txt('Results and evaluation\nresults/common_metrics.json  •  results/common_metrics.csv\nscripts/metrics.py  •  scripts/compare_models.py\nresults/tracker_comparison_jobs.json  •  per-run run.json',.65,2.25,12,1.4,size=20)
    txt('Validation\n9 numerical / coordinate tests passed. All 22 overlays decoded with verified frame counts and FPS.\nOriginal reference hashes and model checkpoints are recorded.',.65,3.95,12,1.3,size=20)
    txt('Primary sources\nmu0-wm.github.io  •  github.com/facebookresearch/co-tracker\ngithub.com/google-deepmind/tapnet  •  github.com/aharley/alltracker',.65,5.65,12,1.1,size=18,color=TEAL)
    note('Official TAP-Vid metric source: https://github.com/google-deepmind/tapnet/blob/main/tapnet/evaluation_datasets.py . Project method docs: docs/Common_Tracking_Metrics_zh.md; docs/Tracking_Model_Comparison_zh.md; docs/Two_Clip_Comparison_Results_zh.md. Complete reproducibility metadata and source hashes are embedded in speaker notes of each video slide. Slurm jobs 5704602, 5704603, 5704607, 5704608, 5704614, 5704615 all completed with exit 0. This deck was built by scripts/build_tracking_presentation.py.')

def video_slide(mid,clip,historical=False):
    m=METHODS[mid];d=m['details'][clip];metrics=m['per_clip'][clip];run=ROOT/d['run']
    cliplabel='ALOHA / 5–10 s' if clip==CLIPS[0] else 'YouTube cloth'
    new(SHORT[mid],section='HISTORICAL RUN' if historical else 'EMBEDDED OVERLAYS',subtitle=cliplabel+('  •  One clip only; excluded from paired aggregate' if historical else '  •  Fixed human queries'))
    txt(f'δ avg  {pct(metrics["delta_avg"])}      AJ  {pct(metrics["average_jaccard"])}      Visible recall  {pct(metrics["pred_visible_recall"])}',.65,2.17,12,.45,size=20,color=TEAL,bold=True)
    box(.52,2.88,6,3.78,INK);box(6.77,2.88,6,3.78,INK)
    po,t=poster(run)
    movie(run/'reference_overlay.mp4',po,.57,2.93,5.9,3.68)
    movie(run/'reference_labeled_overlay.mp4',po,6.82,2.93,5.9,3.68)
    om=json.loads((run/'overlay_manifest.json').read_text())
    txt(f'ORIGINAL  |  {om["full_frames"]} frames / {om["full_fps"]:g} fps',.66,2.68,5.7,.2,size=11,bold=True)
    txt(f'GT REVIEW  |  {len(om["labeled_source_frames"])} samples / 2 fps',6.91,2.68,5.7,.2,size=11,bold=True)
    txt('Green = GT / query    Pink + = visible prediction    Gray × = invisible prediction',.65,6.8,12,.25,size=12,color=MUTED)
    meta=json.loads((run/'run.json').read_text())
    note(json.dumps({'run':d['run'],'job_id':d['job_id'],'poster_source_frame':t,'metrics':metrics,
         'source_sha256':meta['input_metadata']['source_sha256'],'reference_sha256':d['reference_sha256'],
         'query_sha256':d['query_sha256'],'repo_commit':meta['repo_commit'],'checkpoint_sha256':meta['checkpoint_sha256'],
         'internal_hw':meta['internal_hw'],'visibility_threshold':meta.get('visibility_threshold'),
         'tracking_mode':meta.get('tracking_mode','offline'),'media':'Both MP4 files are embedded; click to play in desktop PowerPoint Slide Show.'},indent=2))

def save():
    out=DEST/'Mu0_Tracking_Audit_EN.pptx';prs.save(out)
    for i,im in enumerate(slides,1):im.save(PREV/f'slide_{i:02d}.jpg',quality=90)
    slides[0].save(DEST/'Mu0_Tracking_Audit_EN_Static_Preview.pdf',save_all=True,append_images=slides[1:],resolution=S)
    thumbw=400;thumbh=225;cols=4;rows=math.ceil(len(slides)/cols)
    sheet=Image.new('RGB',(cols*thumbw,rows*(thumbh+28)),'#d5e0e8');sd=ImageDraw.Draw(sheet)
    for i,im in enumerate(slides):
        x=(i%cols)*thumbw;y=(i//cols)*(thumbh+28);sheet.paste(im.resize((thumbw,thumbh)),(x,y));sd.text((x+8,y+thumbh+4),f'Slide {i+1:02d}',fill='black')
    sheet.save(DEST/'slide_contact_sheet.jpg',quality=92)
    (DEST/'slide_text_EN.md').write_text('\n\n'.join(f'## Slide {i+1}\n\n'+'\n\n'.join(text) for i,text in enumerate(all_text)))
    (DEST/'embedded_media_manifest.json').write_text(json.dumps(media,indent=2))
    (DEST/'README.txt').write_text('ENGLISH PRESENTATION\n\nMu0_Tracking_Audit_EN.pptx: editable text/tables with 22 embedded H.264 MP4 overlays.\nOpen in desktop PowerPoint, enter Slide Show and click a movie to play.\nNo external video files are needed.\n\nMu0_Tracking_Audit_EN_Static_Preview.pdf: static layout preview; no video playback.\nPDF and JPEG previews are generated from the same layout specification, not rendered by PowerPoint.\nSpeaker notes contain per-run metrics, source/reference hashes and checkpoint metadata.\nBuild source: scripts/build_tracking_presentation.py\n')
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        videos=[n for n in z.namelist() if n.startswith('ppt/media/') and n.endswith('.mp4')]
        expected={x['sha256'] for x in media};actual={hashlib.sha256(z.read(n)).hexdigest() for n in videos}
        assert expected==actual and len(media)==22
        slide_xml=[n for n in z.namelist() if n.startswith('ppt/slides/slide') and n.endswith('.xml')]
        assert len(slide_xml)==len(slides)
    reopened=Presentation(out);assert len(reopened.slides)==len(slides)
    validation={'slides':len(slides),'embedded_movie_shapes':len(media),'unique_embedded_mp4':len(videos),
                'all_media_hashes_match_originals':True,'zip_integrity':'passed','pptx_reopen':'passed',
                'layout_text_height_checks':'passed','file_bytes':out.stat().st_size,
                'playback_test':'Package/relationship validation only; desktop PowerPoint playback not available on PACE.',
                'preview_method':'same layout specification rendered with Pillow, not native Office rendering'}
    (DEST/'presentation_validation.json').write_text(json.dumps(validation,indent=2))
    print(json.dumps(validation,indent=2));print(out)

if __name__=='__main__':
    for p in [DEST,ASSETS,PREV]:p.mkdir(parents=True,exist_ok=True)
    build();save()
