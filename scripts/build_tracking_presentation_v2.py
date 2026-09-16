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

ROOT=h.ROOT;DEST=ROOT/'results/presentation_v2';ASSETS=DEST/'assets';PREV=DEST/'previews'
REPORT=json.loads((ROOT/'results/common_metrics.json').read_text())
CLIPS=list(REPORT['clips']);assert len(CLIPS)==3
METHODS={m['id']:m for m in REPORT['methods']}
ORDER=['vggt_tapip3d_progressive','vggt_tapip3d_continuous','cotracker3_online','bootstapir','alltracker']
NAMES={'vggt_tapip3d_progressive':'VGGT + TAPIP3D (progressive)',
       'vggt_tapip3d_continuous':'VGGT + TAPIP3D (continuous)',
       'cotracker3_online':'CoTracker3 online','bootstapir':'BootsTAPIR','alltracker':'AllTracker'}
LABELS=['ALOHA','Shirt folding','Table wiping']
INK='192738';MUTED='647582';TEAL='00858A';WHITE='FFFFFF';PALE='F0F5F6';GRAY='DCE3E7'
S=h.S
txt=h.txt;box=h.box;picture=h.picture;note=h.note
for p in [DEST,ASSETS,PREV]:p.mkdir(parents=True,exist_ok=True)
h.ASSETS=ASSETS
h.prs.core_properties.title='Tracking Audit | Three Clips'
h.prs.core_properties.subject='Fixed-query evaluation methods, results, and GT overlays'

def new(title,subtitle='',footer='Tracking audit · 3 dev clips · 06 Sep 2026'):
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

def analysis_chart():
    plt.rcParams.update({'font.size':11,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(1,2,figsize=(12,4.1),gridspec_kw={'width_ratios':[1,1.05]})
    colors=['#8296A5','#44586A','#4B82B8','#E1A044','#138D88'];taus=[1,2,4,8,16]
    short=['TAPIP3D prog.','TAPIP3D cont.','CoTracker3','BootsTAPIR','AllTracker']
    for mid,color,label in zip(ORDER,colors,short):
        m=METHODS[mid];axes[0].plot(taus,[m['macro']['pck'][str(t)]*100 for t in taus],marker='o',color=color,label=label)
    axes[0].set_xscale('log',base=2);axes[0].set_xticks(taus,taus);axes[0].set_ylim(0,100)
    axes[0].set_xlabel('Error threshold (px @ 256)');axes[0].set_ylabel('PCK (%)');axes[0].set_title('Position accuracy: equal clip weighting')
    axes[0].grid(axis='y',alpha=.2);axes[0].legend(loc='upper left',fontsize=9)
    x=np.arange(3);bw=.15
    for i,(mid,color,label) in enumerate(zip(ORDER,colors,short)):
        axes[1].bar(x+(i-2)*bw,[METHODS[mid]['per_clip'][c]['delta_avg']*100 for c in CLIPS],width=bw,color=color)
    axes[1].set_xticks(x,LABELS);axes[1].set_ylim(0,100);axes[1].set_ylabel('δ avg (%)');axes[1].set_title('Performance changes across clips');axes[1].grid(axis='y',alpha=.2)
    fig.tight_layout();p=ASSETS/'analysis.png';fig.savefig(p,dpi=200);plt.close(fig);return p

def build():
    assert all(METHODS[mid]['macro'] is not None for mid in ORDER),'All three clips must be complete before publishing'
    new('μ0 tracking: what we compare','Keep the video, initial material points and human reference fixed.')
    txt('Original trace extraction',.68,1.95,11.8,.4,size=22,bold=True,color=TEAL)
    xs=[.68,3.7,6.72,9.74]
    for x,label in zip(xs,['RGB video','DINOv2 queries','VGGT geometry','TAPIP3D → 3D tracks']):block(label,x,2.52,2.72,size=17)
    for x in [3.43,6.45,9.47]:txt('→',x,2.69,.28,.35,size=19,color=MUTED)
    txt('Our controlled comparison',.68,3.65,11.8,.4,size=22,bold=True,color=TEAL)
    block('Same RGB + human queries',.68,4.3,3.1,1.1,size=19)
    txt('→',3.98,4.67,.38,.4,size=24,color=MUTED)
    block('VGGT + TAPIP3D → project to 2D',4.57,4.04,4.22,.68,size=17)
    block('CoTracker3 / BootsTAPIR / AllTracker',4.57,4.98,4.22,.68,size=16)
    txt('→',8.99,4.67,.38,.4,size=24,color=MUTED)
    block('Same 2D GT + metrics',9.6,4.3,3.05,1.1,size=19)
    txt('• No later GT resets.  • Same scored points and frames.  • Native model settings are recorded.',.72,6.13,11.9,.75,size=18)
    note('Original pipeline source: mu0 project, https://mu0-wm.github.io/ ; provided World Models x Tracking Review.pdf slide 3. This is a mu0-style fixed-query reconstruction, not exact released TraceExtract. Progressive and continuous TAPIP3D are separate settings. VGGT uses the full input RGB clip; point trackers start at the shared query frame. DINOv2 query selection is not evaluated here.')

    new('Data: one robot clip and two human clips','All inputs retain their original frame order; GT is sparse and independently annotated by one person.')
    for i,(clip,label) in enumerate(zip(CLIPS,LABELS)):
        x=.68+i*4.18;run=ROOT/METHODS['alltracker']['details'][clip]['run'];meta=json.loads((run/'run.json').read_text())
        qs=np.load(run/'predictions.npz')['queries'];m=METHODS['alltracker']['per_clip'][clip]
        txt(label,x,1.9,3.95,.4,size=23,bold=True)
        picture(data_image(clip,run),x,2.49,3.93,2.22)
        duration=meta['frames_run']/meta['input_metadata']['fps'];q=int(qs[0,0])
        txt(f'{duration:.1f} s  ·  {meta["frames_run"]} frames  ·  {len(qs)} points',x,4.96,3.94,.4,size=17,bold=True)
        txt(f'Query frame {q}\n{m["position_count"]} visible GT samples',x,5.51,3.94,.75,size=17,color=MUTED)
    txt('Wiping: 32 ambiguous samples + 4 unlabelled samples excluded; 49 visible + 13 occluded scored.',.72,6.6,11.85,.37,size=15,color=MUTED)
    note('Source metadata and immutable reference hashes: results/tracker_comparison_jobs.json. ALOHA is the original 5–10 s crop. Shirt folding and table wiping are user-provided YouTube human demonstrations, not robot-action-labelled datasets. Wiping queries are at source frame 102; tracker evaluates through frame 392. Of 98 scheduled post-query point/frame samples, 94 are annotated and 32 ambiguous; 49 position and 62 visibility samples are eligible. No GT interpolation. Ground-truth material identity has not been independently adjudicated.')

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

    new('Results: same GT, three clips','Mean scores give each clip equal weight. δ avg and AJ are reported as percentages.')
    rows=[]
    for mid in ORDER:
        m=METHODS[mid];rows.append([NAMES[mid],*[pct(m['per_clip'][c]['delta_avg']) for c in CLIPS],pct(m['macro']['delta_avg']),pct(m['macro']['average_jaccard'])])
    table(['Method','ALOHA δ','Folding δ','Wiping δ','Mean δ','Mean AJ'],rows,[4.42,1.52,1.55,1.57,1.42,1.48],1.96,row_h=.69,size=16)
    txt('Decision rules: TAPIP3D ≥ 0.9; CoTracker3 visibility × confidence > 0.6; AllTracker ≥ 0.6.',.74,6.18,11.9,.3,size=12.5,color=MUTED)
    txt('BootsTAPIR: (1 − sigmoid(occlusion)) × (1 − sigmoid(expected distance)) > 0.5. No GT-based threshold tuning.',.74,6.57,11.9,.3,size=12.5,color=MUTED)
    note('Source: results/common_metrics.json. Three-clip means replace previous two-clip means; previous report retained in results/comparison_20260905_2clips. Only methods with all three clips count. Historical CoTracker3 offline ALOHA-only run remains in the web catalog but is omitted from this concise paired deck. AllTracker decision score is visibility × confidence. Native model resolutions and temporal context differ: this is same-RGB system comparison, not architecture/equal-compute control. Wiping has only 49 visible samples and substantial ambiguous labels, so interpret its score cautiously.')

    new('Analysis: tracking quality depends on the clip','Position accuracy across thresholds and across the three demonstrations.')
    picture(analysis_chart(),.64,1.97,12.08,4.19)
    best_delta=max(ORDER,key=lambda mid:METHODS[mid]['macro']['delta_avg']);best_aj=max(ORDER,key=lambda mid:METHODS[mid]['macro']['average_jaccard'])
    txt(f'Highest mean δ: {NAMES[best_delta]}.  Highest mean AJ: {NAMES[best_aj]}.',.74,6.38,11.9,.38,size=17,bold=True,color=TEAL)
    note('This is a small, single-annotator dev audit. Findings do not prove general cloth superiority or a causal downstream mu0 ceiling. Future steps: blind GT adjudication, more independent robot episodes, DINOv2-fixed query comparison, and controlled intervention on downstream supervision. Figure generated directly from common_metrics.json.')

    for slow in [True,False]:
        for mid in ORDER:video_slide(mid,slow)

def video_slide(mid,slow):
    new(NAMES[mid],('GT review · annotated frames at 2 fps' if slow else 'Appendix · original-speed overlays')+' · Click a video in Slide Show to play.')
    notes=[]
    for i,(clip,label) in enumerate(zip(CLIPS,LABELS)):
        x=.68+i*4.18;m=METHODS[mid]['per_clip'][clip];details=METHODS[mid]['details'][clip];run=ROOT/details['run']
        txt(label,x,1.91,3.94,.38,size=22,bold=True)
        po,t=h.poster(run)
        path=run/('reference_labeled_overlay.mp4' if slow else 'reference_overlay.mp4')
        h.movie(path,po,x,2.57,3.93,3.58)
        txt(f'δ {pct(m["delta_avg"])}   AJ {pct(m["average_jaccard"])}',x,6.35,3.94,.37,size=18,bold=True,color=TEAL)
        meta=json.loads((run/'run.json').read_text());notes.append({'clip':clip,'run':details['run'],'poster_source_frame':t,'metrics':m,'run_metadata':{k:meta.get(k) for k in ['query_start_frame','frames_tracked','prequery_policy','repo_commit','checkpoint_sha256','query_sha256','internal_hw','visibility_threshold']},'reference_sha256':details['reference_sha256']})
    note(json.dumps({'legend':'Green ring = GT/query; pink + = predicted visible; gray x = predicted hidden. No GT interpolation.','timing':'2 fps inspection only, not source timing' if slow else 'Original complete 250/761/393 frames at 50/30/30 FPS. Wiping begins tracking at102; earlier source frames show video without predictions.','runs':notes},indent=2))

def save():
    out=DEST/'Trackers_Audit_EN_3clips.pptx';h.prs.save(out)
    for i,im in enumerate(h.slides,1):im.save(PREV/f'slide_{i:02d}.jpg',quality=92)
    h.slides[0].save(DEST/'Trackers_Audit_EN_3clips_Preview.pdf',save_all=True,append_images=h.slides[1:],resolution=S)
    sheet=Image.new('RGB',(1600,253*math.ceil(len(h.slides)/4)),'#e7ecee');draw=ImageDraw.Draw(sheet)
    for i,im in enumerate(h.slides):
        x=(i%4)*400;y=(i//4)*253;sheet.paste(im.resize((400,225)),(x,y));draw.text((x+8,y+231),f'Slide {i+1:02d}',fill='black')
    sheet.save(DEST/'slide_contact_sheet.jpg',quality=94)
    (DEST/'slide_text_EN.md').write_text('\n\n'.join(f'## Slide {i+1}\n\n'+'\n\n'.join(t) for i,t in enumerate(h.all_text)))
    (DEST/'embedded_media_manifest.json').write_text(json.dumps(h.media,indent=2))
    (DEST/'README.txt').write_text('Concise English deck: 4 core slides + 1 analysis + 5 slow-video slides + 5 original-speed appendix slides.\nAll 30 MP4 overlays are embedded; no external video files needed.\nUse desktop PowerPoint Slide Show, click a video to play.\nStatic PDF/JPEG previews come from the same layout specification, not native Office rendering.\nStyle reference: docs/World Models x Tracking Review.pdf and its PPTX.\nThe Windows-only C:/Users/danny/Downloads/Trackers_Audit.pdf was not accessible on PACE.\nScored source: results/common_metrics.json. Older two-clip deck is preserved in results/presentation.\n')
    ns={'a':'http://schemas.openxmlformats.org/drawingml/2006/main','p':'http://schemas.openxmlformats.org/presentationml/2006/main'}
    with zipfile.ZipFile(out) as z:
        assert z.testzip() is None
        video_names=[n for n in z.namelist() if n.startswith('ppt/media/') and n.endswith('.mp4')]
        assert len(video_names)==30==len(h.media)
        assert {hashlib.sha256(z.read(n)).hexdigest() for n in video_names}=={m['sha256'] for m in h.media}
        references=0
        for i in range(1,len(h.slides)+1):
            xml=etree.fromstring(z.read(f'ppt/slides/slide{i}.xml'));rels=etree.fromstring(z.read(f'ppt/slides/_rels/slide{i}.xml.rels'))
            count=len(xml.findall('.//a:videoFile',ns));references+=count
            internal=[r for r in rels if r.get('Type','').endswith('/video')]
            assert count==len(internal) and all(r.get('TargetMode')!='External' for r in internal)
            assert len(xml.findall('.//p:timing',ns))==(1 if count else 0)
            for t in xml.findall('.//a:t',ns):assert not any('\u4e00'<=c<='\u9fff' for c in (t.text or ''))
        assert references==30
    assert len(Presentation(out).slides)==15
    validation={'slides':15,'core_method_result_slides':4,'analysis_slides':1,'slow_review_slides':5,'original_speed_appendix_slides':5,
                'embedded_mp4':30,'media_hashes_match_originals':True,'all_video_relationships_internal':True,
                'layout_height_checks':'passed','zip_integrity':'passed','english_slide_text':'passed','pptx_reopen':'passed',
                'file_bytes':out.stat().st_size,'native_powerpoint_playback':'not available on PACE; package and timing verified',
                'style_reference':'docs/World Models x Tracking Review.pdf','windows_draft_available':False}
    (DEST/'presentation_validation.json').write_text(json.dumps(validation,indent=2));print(json.dumps(validation,indent=2));print(out)

if __name__=='__main__':build();save()
