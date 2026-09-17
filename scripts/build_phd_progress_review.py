"""Editable Traditional Chinese progress deck and same-layout PDF preview.

All result charts read frozen JSONs. Text and diagrams are editable in PPTX.
The PDF is generated from the shared layout, not native Office rendering.
"""
import hashlib, html, json, math, re, zipfile
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image, ImageDraw, ImageFont
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.oxml.xmlchemy import OxmlElement

ROOT=Path(__file__).resolve().parents[1]
DEST=ROOT/'results/phd_progress_20260917';ASSETS=DEST/'assets';PREV=DEST/'previews'
DOC=ROOT/'docs/experiments/2026-09-17-review'
for p in [DEST,ASSETS,PREV]:p.mkdir(parents=True,exist_ok=True)
REPORT=json.loads((ROOT/'results/common_metrics.json').read_text());METHODS={x['id']:x for x in REPORT['methods']};CLIPS=list(REPORT['clips'])
DEPTH={x['method']:x for x in json.loads((ROOT/'docs/experiments/2026-09-16-phase2/depth_summary.json').read_text())}
DOT=json.loads((ROOT/'docs/experiments/2026-09-16-phase2/dot_results.json').read_text())
EXT=json.loads((DOC/'extended_dot_results.json').read_text())
SURFACE=json.loads((DOC/'surface_identity_diagnostic.json').read_text())
COW=json.loads((DOC/'cowtracker_six_clip.json').read_text())
SENS=json.loads((DOC/'six_clip_sensitivity.json').read_text());SPLINE=json.loads((DOC/'spline_diagnostic.json').read_text())['records']
ORDER=['vggt_tapip3d_progressive','vggt_tapip3d_continuous','cotracker3_online','bootstapir','alltracker']
LABEL={'vggt_tapip3d_progressive':'VGGT + TAPIP3D / prog.','vggt_tapip3d_continuous':'VGGT + TAPIP3D / cont.','cotracker3_online':'CoTracker3 online','bootstapir':'BootsTAPIR','alltracker':'AllTracker','official':'TrackDeform3D','tapip3d':'TAPIP3D'}
INK='162D3B';TEAL='087F83';RED='C65348';AMBER='AF771C';BLUE='3E6DA6';MUTED='586B75';BG='F7F9FA';PALE='EAF3F3';WHITE='FFFFFF';LINE='DCE4E8'
COLORS={'official':'#AF771C','tapip3d':'#087F83','alltracker':'#3E6DA6','cotracker3_online':'#9570A7'}
if COW['complete']:
    METHODS['cowtracker']=COW;ORDER.append('cowtracker');LABEL['cowtracker']='CoWTracker';COLORS['cowtracker']='#C65348'
LABEL['cowtracker']='CoWTracker';COLORS['cowtracker']='#C65348'
LABEL['spatracker_v2']='SpatialTrackerV2';COLORS['spatracker_v2']='#667A37'
SW,SH,S=13.333333,7.5,144
FONT='/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc';BOLD='/usr/share/fonts/google-noto-cjk/NotoSansCJK-Bold.ttc'
plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,'axes.spines.right':False,'axes.labelcolor':'#'+INK,'text.color':'#'+INK,'axes.titleweight':'bold','savefig.facecolor':'white'})
prs=Presentation();prs.slide_width=Inches(SW);prs.slide_height=Inches(SH)
prs.core_properties.title='Deformable Tracking: Evidence, Mechanisms, and World-Model Implications'
prs.core_properties.author='Mu0 Tracking Audit';prs.core_properties.subject='PhD progress discussion, 17 September 2026; Traditional Chinese'
slides=[];contents=[];layout=[];media=[]

def rgb(c):return tuple(bytes.fromhex(c))
def box(x,y,w,h,fill=WHITE,border=None):
    sh=slide.shapes.add_shape(MSO_SHAPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h));sh.fill.solid();sh.fill.fore_color.rgb=RGBColor.from_string(fill)
    if border:sh.line.color.rgb=RGBColor.from_string(border)
    else:sh.line.fill.background()
    draw.rectangle((round(x*S),round(y*S),round((x+w)*S),round((y+h)*S)),fill=rgb(fill),outline=rgb(border) if border else None)
    return sh

def text(value,x,y,w,h,size=20,bold=False,color=INK):
    value=str(value).replace('PCK₂%','PCK@2%').replace('PCK₄','PCK@4').replace('J₄','J@4').translate(str.maketrans('₀₂₄','024'));font=ImageFont.truetype(BOLD if bold else FONT,round(size*S/72),index=3)
    lines=[]
    for paragraph in value.split('\n'):
        current=''
        # Keep Latin words intact, allow CJK line breaks.
        tokens=re.findall(r'[A-Za-z0-9_./%+−≥≤=×→δμτ]+|\s+|.',paragraph)
        for token in tokens:
            proposed=current+token
            if current and draw.textlength(proposed,font=font)>w*S:
                lines.append(current.rstrip());current=token.lstrip()
            else:current=proposed
        lines.append(current.rstrip())
    leading=size/72*1.25
    assert len(lines)*leading<=h+.025,('overflow',len(slides),value,size,len(lines),h)
    assert x>=0 and y>=0 and x+w<=SW+.01 and y+h<=SH+.01,('bounds',value)
    sh=slide.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h));tf=sh.text_frame;tf.clear();tf.word_wrap=False
    tf.margin_left=tf.margin_right=tf.margin_top=tf.margin_bottom=0
    for i,l in enumerate(lines):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph();p.text=l;p.font.name='Noto Sans CJK TC';p.font.size=Pt(size);p.font.bold=bold;p.font.color.rgb=RGBColor.from_string(color);p.space_before=Pt(0);p.space_after=Pt(0);p.line_spacing=Pt(size*1.25)
        rpr=p._p.get_or_add_pPr().get_or_add_defRPr();ea=OxmlElement('a:ea');ea.set('typeface','Noto Sans CJK TC');rpr.append(ea)
        draw.text((round(x*S),round((y+i*leading)*S)),l,font=font,fill=rgb(color),anchor='lt')
    contents[-1]['text'].append(value);layout.append({'slide':len(slides),'text':value,'box':[x,y,w,h],'font_pt':size,'lines':len(lines)})
    return sh

def picture(p,x,y,w,h):
    im=Image.open(p).convert('RGB');scale=min(w/im.width,h/im.height);iw,ih=im.width*scale,im.height*scale;xx=x+(w-iw)/2;yy=y+(h-ih)/2
    slide.shapes.add_picture(str(p),Inches(xx),Inches(yy),width=Inches(iw),height=Inches(ih));canvas.paste(im.resize((round(iw*S),round(ih*S)),Image.Resampling.LANCZOS),(round(xx*S),round(yy*S)))

def new(title,kicker='研究進度',subtitle='',source='',note='',dark=False):
    global slide,canvas,draw
    slide=prs.slides.add_slide(prs.slide_layouts[6]);slide.background.fill.solid();slide.background.fill.fore_color.rgb=RGBColor.from_string(INK if dark else BG)
    canvas=Image.new('RGB',(round(SW*S),round(SH*S)),rgb(INK if dark else BG));draw=ImageDraw.Draw(canvas);slides.append(canvas);contents.append({'title':title,'text':[],'notes':note,'source':source})
    text('PHD PROGRESS  /  '+kicker,.55,.27,12,.28,11,True,'69D1C8' if dark else TEAL)
    text(title,.55,.83,12.2,.76,29,True,WHITE if dark else INK)
    if subtitle:text(subtitle,.58,1.65,12.1,.55,16,False,'C2D5DF' if dark else MUTED)
    text(source or '本地固定資料實驗；非一般化 benchmark 排名',.58,7.03,11.7,.29,9.2,False,'C2D5DF' if dark else MUTED)
    text(f'{len(slides):02d}',12.3,7.00,.5,.32,12,True,'69D1C8' if dark else TEAL)
    slide.notes_slide.notes_text_frame.text=note+'\n\nSources / provenance:\n'+source

def takeaway(s,color=TEAL):
    box(.56,6.25,12.2,.58,PALE);box(.56,6.25,.055,.58,color);text(s,.74,6.38,11.86,.35,17,True,color)

def card(title,body,x,y,w,h=2.5,color=TEAL):
    box(x,y,w,h);box(x,y,.05,h,color);text(title,x+.18,y+.18,w-.36,.52,20,True,color);text(body,x+.18,y+.89,w-.36,h-1.02,18)

def table(headers,rows,widths,y=2.25,rh=.62,fs=16,x=.58):
    hh=.58;xx=x
    for val,w in zip(headers,widths):box(xx,y,w,hh,INK);text(val,xx+.12,y+.13,w-.24,hh-.14,fs-1,True,WHITE);xx+=w
    for i,row in enumerate(rows):
        xx=x
        for j,(val,w) in enumerate(zip(row,widths)):
            box(xx,y+hh+i*rh,w,rh,WHITE if i%2==0 else 'EDF2F5');text(val,xx+.12,y+hh+i*rh+.14,w-.24,rh-.17,fs,j==0);xx+=w

def chart(fig,name):
    p=ASSETS/(name+'.png');fig.savefig(p,dpi=190,bbox_inches='tight');plt.close(fig);return p

def dot(scene,method,stride=1):return next(x for x in DOT+EXT if x['scene']==scene and x['method']==method and x['stride']==stride)

def gap_chart():
    fig,ax=plt.subplots(figsize=(11.5,3.55));yy=np.arange(len(ORDER));d=np.array([METHODS[m]['group_macro']['deformable']['delta_avg']*100 for m in ORDER]);r=np.array([METHODS[m]['group_macro']['rigid']['delta_avg']*100 for m in ORDER])
    ax.barh(yy-.18,d,.32,color='#'+TEAL,label='Deformable (3 clips)');ax.barh(yy+.18,r,.32,color='#'+BLUE,label='Rigid (3 clips)')
    for i,(a,b) in enumerate(zip(d,r)):ax.text(a+.7,i-.18,f'{a:.1f}',va='center',fontsize=10);ax.text(b+.7,i+.18,f'{b:.1f}',va='center',fontsize=10);ax.text(76,i,f'{b-a:.1f} pp',va='center',color='#'+RED,weight='bold')
    ax.set(yticks=yy,yticklabels=[LABEL[m] for m in ORDER],xlim=(0,91),xlabel='2D delta average (%) — higher is better');ax.invert_yaxis();ax.legend(loc='lower center',bbox_to_anchor=(.5,1.01),ncol=2,frameon=False);ax.grid(axis='x',alpha=.15);return chart(fig,'group_gap')

def heatmap():
    v=np.array([[METHODS[m]['per_clip'][c]['delta_avg']*100 for c in CLIPS] for m in ORDER]);fig,ax=plt.subplots(figsize=(11.4,3.25));ax.imshow(v,vmin=0,vmax=100,cmap='YlGnBu',aspect='auto')
    ax.set(xticks=range(6),xticklabels=['ALOHA tissue','Shirt folding','Table wiping','Yellow block','Patterned tray','Rubik cube'],yticks=range(len(ORDER)),yticklabels=[LABEL[m] for m in ORDER]);ax.tick_params(axis='x',labelsize=9)
    for i in range(len(ORDER)):
        for j in range(6):ax.text(j,i,f'{v[i,j]:.1f}',ha='center',va='center',color='white' if v[i,j]>50 else '#'+INK)
    ax.axvline(2.5,color='white',lw=4);return chart(fig,'per_clip')

def pck_chart():
    fig,axes=plt.subplots(1,2,figsize=(11.6,3.2),sharey=True)
    for ax,group in zip(axes,['deformable','rigid']):
        for m,co in [('vggt_tapip3d_progressive',RED),('vggt_tapip3d_continuous',AMBER),('alltracker',BLUE),('cotracker3_online',TEAL)]+([('cowtracker','9570A7')] if COW['complete'] else []):
            vals=METHODS[m]['group_macro'][group]['pck'];ax.plot([1,2,4,8,16],[100*vals[str(x)] for x in [1,2,4,8,16]],'-o',color='#'+co,label=LABEL[m])
        ax.set(title=group.capitalize(),xlabel='Error threshold (px @ 256)',xticks=[1,2,4,8,16],ylim=(0,100));ax.grid(alpha=.2)
    axes[0].set_ylabel('PCK (%)');axes[1].legend(fontsize=8,loc='lower right',frameon=False);return chart(fig,'pck')

def depth_chart():
    sets=[['original_bilinear_self_init','nearest_native_init','boundary_aware_native_init','alltracker_native_nearest_lift'],['bilinear','nearest','boundary_aware','estimated']]
    names=[['Original','Native init\n+ nearest','Native init\n+ edge-aware','AllTracker'],['Bilinear','Nearest','Edge-aware','Estimated']]
    fig,axes=plt.subplots(1,2,figsize=(11.7,3.45),sharey=True)
    for ax,ss,nn,title in zip(axes,sets,names,['INPUT depth initialization','Identical GT 3D initialization (oracle)']):
        vals=[100*DEPTH[m]['delta_avg'] for m in ss];ax.bar(range(4),vals,color=['#'+MUTED,'#'+TEAL,'#'+TEAL,'#'+BLUE]);ax.set(xticks=range(4),xticklabels=nn,ylim=(0,100),title=title)
        for i,v in enumerate(vals):ax.text(i,v+1.5,f'{v:.2f}',ha='center',fontsize=11)
        ax.tick_params(axis='x',labelsize=9);ax.grid(axis='y',alpha=.15)
    axes[0].set_ylabel('2D delta average (%)');return chart(fig,'depth_control')

def dot_chart():
    fig,axes=plt.subplots(1,2,figsize=(11.5,3.3),sharey=True);order=['official','tapip3d','alltracker','cotracker3_online']+[m for m in ['cowtracker','spatracker_v2'] if any(r['method']==m and r['scene']=='C05' and r['stride']==1 for r in EXT)]
    for ax,sc in zip(axes,['C01','C05']):
        for i,m in enumerate(order):
            v=dot(sc,m)['results']['visible'];p=v['relative_pck']['0.02']*100;c=v['finite_fraction']*100
            ax.bar(i,p,color=COLORS[m],width=.6);ax.plot(i,c,'k_',markersize=23,markeredgewidth=2);ax.text(i,p-7 if p>=10 else p+2,f'{p:.1f}',ha='center',color='white' if p>=10 else '#'+INK,weight='bold');ax.text(i,103,f'{c:.1f}%',ha='center',fontsize=9)
        ax.set(title=sc,xticks=range(len(order)),xticklabels=[{'official':'TD3D','tapip3d':'TAPIP','alltracker':'All','cotracker3_online':'Co3','cowtracker':'CoW','spatracker_v2':'SpatialV2'}[m] for m in order],ylim=(0,114));ax.tick_params(axis='x',labelsize=9);ax.grid(axis='y',alpha=.15)
    axes[0].set_ylabel('3D PCK @ 2% diagonal (%)');return chart(fig,'dot_pck_coverage')

def corner_chart():
    fig,axes=plt.subplots(1,2,figsize=(11.5,3.3));order=['official','no_corner_replacement','no_contour_erosion'];xx=np.arange(2)
    for ax,subset,title in zip(axes,['corners','all_nodes'],['Corner material error','All-node material error']):
        for j,(m,col) in enumerate(zip(order,[AMBER,MUTED,TEAL])):
            v=[dot(sc,m)['results'][subset]['epe_mean'] for sc in ['C01','C05']];ax.bar(xx+(j-1)*.24,v,.22,label=['Official','No replacement','No erosion'][j],color='#'+col)
            for i,a in enumerate(v):ax.text(xx[i]+(j-1)*.24,a+.08,f'{a:.2f}',ha='center',fontsize=9)
        ax.set(title=title,xticks=xx,xticklabels=['C01','C05'],ylabel='EPE (PLY units)',ylim=(0,9 if subset=='corners' else 3.3));ax.grid(axis='y',alpha=.15)
    axes[0].legend(fontsize=9,frameon=False);return chart(fig,'corner_tradeoff')

def spline_chart():
    fig,axes=plt.subplots(1,2,figsize=(11.5,3.3))
    for ax,sc in zip(axes,['C01','C05']):
        rr={r['method']:r for r in SPLINE if r['scene']==sc and r['n_ctrl']==10};names=['reference','official','tapip3d','alltracker','cotracker3_online'];raw=[rr[m]['raw_paired']['mean'] for m in names];fit=[rr[m]['fitted_paired']['mean'] for m in names];x=np.arange(5)
        ax.bar(x-.17,raw,.32,color='#'+MUTED,label='Raw');ax.bar(x+.17,fit,.32,color='#'+TEAL,label='Spline D=10');ax.set(title=sc,xticks=x,xticklabels=['GT','TrackDeform','TAPIP3D','AllTracker','CoTracker3'],ylabel='Paired material EPE (PLY units)');ax.tick_params(axis='x',labelsize=8)
        for i,(a,b) in enumerate(zip(raw,fit)):ax.text(i,max(a,b)+.05,f'{a:.2f} / {b:.2f}',ha='center',fontsize=8)
        ax.set_ylim(0,max(raw+fit)*1.3);ax.grid(axis='y',alpha=.15)
    axes[0].legend(fontsize=9,frameon=False);return chart(fig,'spline_audit')

def freq_chart():
    fig,axes=plt.subplots(1,2,figsize=(11.5,3.4))
    for ax,sc in zip(axes,['C01','C05']):
        for m in ['official','tapip3d','alltracker','cotracker3_online']+[m for m in ['cowtracker','spatracker_v2'] if sum(r['method']==m for r in EXT)>=8]:
            ax.plot([1,2,3,6],[100*dot(sc,m,s)['results']['common_visible']['relative_pck']['0.02'] for s in [1,2,3,6]],'-o',label=LABEL[m],color=COLORS[m])
        ax.set(title=sc,xlabel='Frame stride (not physical FPS)',ylabel='Material PCK @ 2% diagonal (%)',xticks=[1,2,3,6],ylim=(0,105));ax.grid(alpha=.2)
    axes[0].legend(fontsize=8,frameon=False);return chart(fig,'frequency')

def build():
    new('Deformable tracking：錯誤在哪裡，會限制什麼？','研究問題',source='17 SEP 2026  |  Controlled inference + material-identity diagnostics  |  No training',dark=True,note='開場先給目前答案：六片上差距存在，但還沒有把 deformation 從遮擋、紋理等因素隔離。幾何與材料身分都有具體介入證據；world-model 因果鏈尚未閉合。今天目標是決定下一個最能否證假設的實驗，不是排列所有跑過的 jobs。')
    text('從 μ₀-style trace extraction\n走向可驗證的 world-model 瓶頸',.65,2.1,11.8,1.3,31,True,WHITE)
    for x,num,label in [(0.65,'26–37 pp','原五設定 rigid − deformable 的 2D δ 差距'),(4.9,'+9.58 pp','LSFO 修正深度流程後的 2D δ 改善'),(9.1,'尚未','證明改善 traces 能改善 forecasting')]:
        text(num,x,4.05,3.6,.73,33,True,'69D1C8');text(label,x,4.98,3.6,1.0,18,False,'D2E0E7')
    text('28 頁核心論證 ＋ 8 頁附錄；數字來自本地實驗，主張保留證據邊界。',.65,6.45,12,.4,16,False,'D2E0E7')

    new('研究主張需要三段證據，現在完成到第二段','因果鏈',subtitle='Tracker 使用整段影片做量測；world model 根據觀察預測未來。兩者不能混為一談。',source='μ₀: arxiv.org/abs/2606.13769  |  docs/Experiment_Summary_zh_TW.md',note='我們操弄深度、初始化、角點與輪廓，測的是 retrospective tracking，不是未來生成。①材料與難度共變，因此第一箭頭仍有混淆。②介入確實改變 tracking，但尚未直接介入訓練 labels。③forecasting 和 control 都沒有跑。Teacher error 不是 student 的理論硬上限；隨機噪聲可能被平均掉，動作相關系統偏差更值得查。')
    card('① 觀察差距','Deformable clips\n追蹤分數較低\n\n已觀察；非因果材質效應',.6,2.5,3.8,2.8)
    text('→',4.52,3.42,.4,.5,27,True,TEAL)
    card('② 定位 trace 錯誤','初始深度／取樣\n材料身分／結構約束\n\n已有受控介入',4.95,2.5,3.4,2.8)
    text('→',8.48,3.42,.4,.5,27,True,AMBER)
    card('③ 驗證模型影響','替換 supervision\n量測未來軌跡與控制\n\n尚未測試',8.9,2.5,3.8,2.8,AMBER)
    takeaway('核心假設：與折疊／接觸相關的系統性 trace 偏差，會讓模型學錯未來運動。')

    new('三套資料，各自回答不同問題','證據範圍',subtitle='跨資料集的分數不直接比較；不能把合成幾何實驗當成布料因果證據。',source='Six_Clip_Comparison_Results_zh.md  |  phase1/RESULTS.md  |  phase2/PROTOCOL.md',note='六片只有稀疏單人2D GT，真實三個deformable包含ALOHA紙巾、shirt、wipe；rigid物件三種，未配對。LSFO20片是一般合成場景，8個保守source groups。DOT前120幀、36nodes，10scene gate只通過C01/C05；reference mesh生成depth/mask，尺度未驗證為米。不把多幀當獨立樣本。')
    card('真實 3＋3','3 deformable＋3 rigid\n人工材料點 2D reference\n\n問：落差有多大？\n不能驗證：3D 正確性',.6,2.37,4.0,3.5)
    card('LSFOdyssey ×20','固定相機、depth 介入\n合成 2D／3D reference\n\n問：幾何處理影響多大？\n不是專門 cloth benchmark',4.78,2.37,3.95,3.5,BLUE)
    card('DOT ×2','固定材料座標、120 幀\nReference-derived depth\n\n問：有沒有追住同一點？\n限制：短片、特權幾何',8.91,2.37,3.82,3.5,AMBER)
    takeaway('本次只保留能區分原因的核心實驗；工程 smoke tests 不放進研究主結果。')

    new('2D 指標：位置對不對，以及可見性判得對不對','METRICS / 2D',subtitle='共用 GT 分母；模型說「看不見」不能免除人工可見點的位置錯誤。',source='scripts/metrics.py  |  sparse-tapvid-first-v1  |  Official TAP-Vid formula parity checked',note='V為GT可見且有位置的post-query samples，e=sqrt(((xp-xg)*256/W)^2+((yp-yg)*256/H)^2)。PCKτ=mean_V[e<τ]，δ為τ1,2,4,8,16平均。GT可見且prediction visible且位置命中才是TP。FP為pred visible但GT hidden或位置未命中。J=TP/(|V|+FP)，AJ是五閾值均值。Ambiguous/unlabeled/query frame排除，不插值。缺失設inf。各片先算再等權，不合併樣本。例：GT visible2點，Avisible e3、Bhidden e10；C GT hidden predvisible，τ4 PCK1/2，J1/(2+1)。')
    card('δ avg ↑：位置命中率','e：換算至 256×256 的像素誤差\nPCKτ = 可見 GT 中 e < τ 的比例\nδ = 五個 PCK 的平均\nτ = 1、2、4、8、16 px',.6,2.35,6.0,2.6)
    card('AJ ↑：可用的可見追蹤','Jτ = TPτ /（可見 GT 數＋FPτ）\nTP：可見且位置正確的預測\nFP：誤報可見，或可見但位置錯\nAJ = 五個 Jτ 的平均',6.8,2.35,5.92,2.6,BLUE)
    text('例：GT 可見 A、B；A 誤差 <4 px，B 預測不可見；另誤報遮擋點 C 可見。',.73,5.2,11.9,.43,18)
    text('PCK₄ = 1/2 = 50%       J₄ = 1/(2+1) = 33.3%',.73,5.77,11.9,.4,20,True,TEAL)
    takeaway('δ 的落差不受 visibility threshold 影響；AJ 另外揭露 supervision 的可用性。')

    new('Deformable 較差，而且落差不只出現在 μ₀-style','結果 / 真實 3＋3',subtitle='每組三片等權平均；右側為 rigid − deformable 的百分點差距。',source='results/common_metrics.json  |  Human reference v0; no matched-material design',note='原五設定gap26.37–37.38pp。TAPIPcontinuous21.70vs59.08, gap37.38；progressive15.66vs45.48 gap29.82。All35.55vs61.92 gap26.37。不能使用relative百分比混淆pp，也不能將跨場景gap解釋為材質因果。')
    picture(gap_chart(),.58,2.2,12.14,3.7)
    takeaway('新增 CoWTracker：38.14% vs 71.16%；位置更準，deformable 落差仍有 33.03 pp。')

    new('新分析：拿掉最難的擦桌片，差距仍然存在','敏感度 / 2026-09-17',subtitle='平均值不是全部：比較逐片表現，並檢查結果是否被單一片段主導。',source='results/common_metrics.json  |  review/six_clip_sensitivity.json  |  Post hoc descriptive analysis',note='Leave-one-out每次僅從一個group移除一片，另組仍3片，列min/max不是CI。去掉wipe是固定的敏感度分析，不取代fullset。AllTracker相對continuous的提升在deformable13.85pp、rigid2.84pp，差11.01pp；此interaction只是描述，訓練/解析度/場景混淆仍在。')
    picture(heatmap(),.58,2.14,12.1,3.15)
    ss={r['method']:r for r in SENS['group_sensitivity']}
    text(f"去掉擦桌：TAPIP3D cont. 的 group gap 仍為 {ss['vggt_tapip3d_continuous']['without_wipe_gap_pp']:.1f} pp；AllTracker 仍為 {ss['alltracker']['without_wipe_gap_pp']:.1f} pp。",.72,5.55,11.9,.44,18,True)
    takeaway('支持「這批資料上的落差不是只由擦桌造成」；仍不能隔離 deformation 本身。')

    new('差距體現在可見點的位置，不只是可見性閾值','誤差表現',subtitle='同一批資料，多個位置閾值都觀察到落差；曲線呈現容許誤差增加後能救回多少點。',source='results/common_metrics.json: group_macro.pck  |  δ ignores predicted visibility',note='使用1,2,4,8,16 normalizedpx。這頁不聲稱折疊/遮擋因果；我們尚未有獨立事件denseannotation，可視化只是案例。Deformable並非所有閾值或每個場景都同一方法最好。All數據missing0不代表成功。')
    picture(pck_chart(),.6,2.15,12.0,3.65)
    takeaway('2D 分數已顯示可觀測 correspondence／投影錯誤；不能由此判斷深度是否正確。')

    new('先縮小原因：分段與選點 support 都不是完整解釋','機制排查',subtitle='同一份幾何／人工 probes 的小介入，可以削弱「單一因素就能解釋全部」的說法。',source='Six_Clip_Comparison_Results_zh.md  |  First-batch and phase2 results',note='Progressive→continuous並非隔離所有chunkgeometry錯誤，只取消外部tracking重初始化。DINO是64support加人probe，非完整TraceExtract或autoqueryaccuracy。Native lifting只reprojectionexact驗證coord，不是3Daccuracy。表中都對應已完成實驗，不以負結果宣稱因素完全無用。')
    table(['假設','已做介入與結果','目前判斷'],[
        ['都是外部 chunk 接續','Deformable δ：15.66 → 21.70%','有影響；仍落後 2D trackers'],
        ['加 DINO support 就能救回','15.66 → 16.02%；uniform 15.49%','改善小；不是主要修正'],
        ['加 depth 就可當 3D GT','六片回投誤差接近零','只證明轉換一致'],
        ['換 reference depth 一定更準','初版 LSFO δ：86.07 → 77.95%','先查 depth 處理與初始化']], [2.45,5.35,4.35],y=2.35,rh=.76,fs=16)
    takeaway('下一個介入必須直接控制 geometry，不能把剩下誤差全部歸給 tracker 架構。')

    new('Geometry 介入：初始深度與取樣能大幅改變排名','P0 / P0b',subtitle='相同 20 個 LSFO clips、相機、query IDs、checkpoint；兩種初始化協定分開看。',source='phase2/depth_summary.json  |  80 common-GT-init + 40 native-input-init runs',note='左圖實用於supplied-depth benchmark，不代表單目部署：initialquery取nativeinputdepth，nearestworkingdepth。右圖使用GT3Dinitialqueries，是特權診斷。其他modelsettings一致，但automaticdepthROI隨depth變，是pipeline介入的一部分。Original77.95→nearest87.53，edge87.54，All87.63；GTbilinear85.88→nearest88.26。相機一直reference，未做estimatedcameraablation。來源groups8的探索bootstrap不支持宣稱AllTracker優勢/等價。')
    picture(depth_chart(),.58,2.12,12.12,3.65)
    takeaway('不改模型權重即可大幅縮小 2D 平均差距；簡單 nearest 與 boundary-aware 幾乎相同。')

    new('但 3D 仍未解決：典型點改善，離群尾端還在','P0 / 3D 誤差',subtitle='同一組資料；mean 與「各片 median 的平均」必須分開解讀。',source='phase2/depth_summary.json  |  3D uses dataset units; not mm',note='可見GT和query固定。Allnearestmean6.6848 medianofclipmedian.0472；TAPIPnative4.0499/.0433；GT2D4.4542/.0318。GT2D強baseline顯示depth/coordinateconsistency仍出問題，但不代表必然所有error是depthmapmodel本身，querysurface and reference mismatch也可能。meanmedian對照是taildiagnostic，不把它宣稱精确error百分比。')
    table(['設定','平均 3D EPE ↓','平均片內 median ↓'],[
        ['原 TAPIP3D reference pipeline','5.5915','3.2849'],
        ['Native init + boundary-aware','4.0499','0.0433'],
        ['AllTracker + native nearest lift','6.6848','0.0472'],
        ['GT 2D + native nearest lift','4.4542','0.0318']], [6.35,2.9,2.9],y=2.36,rh=.65,fs=18)
    text('GT 2D 都無法保證直接 lifting 的 3D 正確 → 改 tracker 不足以保證乾淨 labels。',.75,5.72,11.85,.4,17,True,RED)
    takeaway('把 correspondence confidence 與 depth confidence 分開，才有機會處理系統性錯誤。')

    new('已有方向：TrackDeform3D 加入幾何與運動約束','RELATED WORK + REPRODUCTION',subtitle='論文假設全程可觀測；主表評邊長／表面誤差，並非獨立材料點 GT。',source='arxiv.org/abs/2603.17068  |  github.com/roahmlab/trackDeform3D-core-tracking  |  Local 15 runs',note='文獻摘要：RGBD自主資料收集，motionconsistency生成smooth geometriccoherent trajectories。此處只概述方法和本地測試，不照搬paper的stateoftheart宣稱。本地CPUcorefabric約1.88FPS Tshirt.96，rope30.9但differenttopology不公平architecturecomparison。時間不含mask/loading/rendering。TshirtEEtoggle no-op，不是activeEE無效。輸入mask/topology特權須明說。')
    card('RGB correspondence 路線','依影像辨認同一個點\nAllTracker／CoTracker3／BootsTAPIR\n\n優勢：外觀身分線索\n缺口：depth 與遮擋後 lifting',.6,2.38,5.96,3.12,BLUE)
    card('幾何圖結構路線','表面、邊長、運動一致性\nTrackDeform3D\n\n優勢：形狀與有效輸出完整\n缺口：形狀合理 ≠ 材料身分正確',6.76,2.38,5.96,3.12,AMBER)
    text('本地 CPU core：fabric ≈1.88 FPS；T-shirt ≈0.96 FPS。非端到端／非 GPU 公平競速。',.73,5.73,11.9,.38,15.7,False,MUTED)
    takeaway('它是值得比較與借用約束的方法；不是已驗證可直接取代 μ₀ teacher 的解法。')

    new('3D 評估：同一個材料點，比貼近同一張表面更嚴格','METRICS / MATERIAL IDENTITY',subtitle='DOT 固定初始 triangle ID＋barycentric binding；後續不以最近表面重新配對。',source='scripts/evaluate_dot_phase2.py  |  GT visible masks; post-initialization samples',note='e_it=||Xhat_it-Xgt_it||2；visibleEPEmean只在finite中平均，coverage=finite/V，PCK.02=mean_V[e/diag0<.02]missinginfinity。diag0為36-nodeinitialGTbboxdiagonal，非depth、非每幀bbox。Fullsetprimary，sharedfinite只secondary。ShapeedgeRMSEtoinputinitial vsDOTcurrentGTdifferentdefinitions不得混淆。例GT4points3finiteallcorrect=>EPE0coverage75PCK75。這能防只挑容易點。')
    card('材料點誤差','EPE = ||預測 XYZ − 同一點 GT||\n越小越好；DOT 單位非 mm\n\n例：追到另一層布，\n表面距離很小但材料 EPE 很大。',.6,2.4,5.95,3.05)
    card('完整性也要評','Coverage = 有限輸出 / GT 可見點\nPCK₂% = 誤差 < 初始對角線 2%\n缺失點在 PCK 中算失敗\n\n4 點只輸出 3 點且全對：\nEPE=0，coverage=PCK=75%',6.78,2.4,5.95,3.05,BLUE)
    takeaway('不能只比較「剩下有效點」的平均誤差，也不能用 shape 指標取代材料點準確率。')

    new('DOT 比較：TAPIP3D 有競爭力，沒有全面贏家','P1 / 兩個 deformable 場景',subtitle='柱：完整可見集合 PCK₂%；黑線與上方數字：finite coverage。Stride 1。',source='phase2/dot_results.json  |  C01/C05, 120 frames, 36 nodes, reference-derived geometry',note='PCK C01TD.883/TAP.932/All.778/Co.831;C05.889/.994/.929/.940。Finite100/100/91.3/92.7 etc。sharedfiniteC01TD.9905<TAP1.4828, C05All.6838<TAP.9866。GT2Dliftstill91%finite due strictbilinearallpositive atmaskboundaries。Rankingdependsmetric/subset不是挑對自己有利。Boundednearestvalidlifting尚未測，所以simplelifting不是最強baseline。')
    picture(dot_chart(),.6,2.17,12.05,3.55)
    takeaway('以完整集合 PCK 與 coverage 為主；兩個場景、參考幾何，不能推廣成通用排名。')

    new('原因消融：角點重偵測假設不成立，erosion 有取捨','P2 / P2b',subtitle='同一初始化；先關閉 corner replacement，再事後追加 contour erosion 消融。',source='phase2/dot_results.json  |  No-corner predeclared; no-erosion adaptive follow-up',note='原假設是corner replacement導致firstupdate drift。C01corners7.651→7.656, C057.737→7.752，幾乎不變。Noerosion2.251/2.327，但allnode1.611/1.738→2.412/2.459。Bothdisabled也不是fix。不是說erosion完全有害或cornerupdates完全沒作用；只說單一機制不足以解釋。Allnodes不同於primaryvisible，但此頁明列以測整圖tradeoff。')
    picture(corner_chart(),.58,2.2,12.1,3.6)
    takeaway('局部角點改善不等於整體改善；新方法必須同時守住材料身分、形狀與 coverage。')

    new('新實驗：B-spline 是瓶頸，還是把錯誤平滑保存？','TARGET DIAGNOSTIC / 2026-09-17',subtitle='官方 μ₀ basis，H=32、D=10；DOT 三個固定 future blocks／scene，沒有訓練。',source='review/spline_diagnostic.json  |  Official bspline_basis.py; μ₀-style fit, not full TraceExtract reproduction',note='程式讀官方basis，fixedcamera uv/W,v/H,z/diag0 anchorrelative，zeroanchorrow、maskedlstsq、noreg/clipping/retiming。對teacher只能讀自身predictions不讀GT。anchors0/32/64 futureblocks1..96不重疊。raw/fitted圖為相同GTvisible且bothfinite點，fullcoverage/PCK另附表。GT fit使用可靠materialGT是oraclecompression；此結果只適用兩短片，不否定長時強變形的representationbottleneck。')
    picture(spline_chart(),.59,2.2,12.08,3.6)
    takeaway('GT 壓縮 EPE 為 0.337／0.225；teacher 誤差未被消除。平滑不能修正材料身分。')

    new('如何選 tracker：按任務缺口，而不是跨資料集排總榜','方法比較 / 本地結果＋方法設計',subtitle='BootsTAPIR 只完成六片 2D；未測 CoWTracker。不同輸入、compute 與時間 context 仍有差異。',source='Local results + official AllTracker / CoTracker3 / BootsTAP / TAPIP3D / TrackDeform3D sources; links in notes',note='Sources: https://alltracker.github.io/ ; https://github.com/facebookresearch/co-tracker ; https://bootstap.github.io/ ; https://tapip3d.github.io/ ; https://arxiv.org/abs/2603.17068 . Method summaries are not claims of current global SOTA. CoTracker online handleslongclips but offlineandfuturecontextdifferent;alltracker dense highres strong6clipδ andAJ;BootsALOHAstrong notalwayswinner. TAPIPnativecorrectedge viable and DOTfullPCKbest. TD geometrydependent mask graphcpu expensive inours. Need calibratedconfidence not compare rawconfidence scalars.')
    table(['方法','對 deformable 的可用優點','主要缺口／使用定位'],[
        ['AllTracker','本批 deformable δ／AJ 最佳；密集對應','2D→3D 仍受 depth／遮擋限制'],
        ['CoTracker3 online','長序列處理；本批 2D 有競爭力','不是 CoWTracker；3D 另需幾何'],
        ['BootsTAPIR','ALOHA 強；外觀追蹤對照','本次沒有 DOT 3D 比較'],
        ['TAPIP3D','幾何可靠時，DOT 完整集合 PCK 強','初始化與 depth 處理敏感'],
        ['TrackDeform3D','形狀約束、完整 graph 輸出','材料點可偏移；需 depth／mask／拓樸']], [2.25,4.93,4.97],y=2.28,rh=.65,fs=15.8)
    takeaway('優先組合可靠外觀 correspondence 與可驗證的幾何約束；直接換 tracker 尚不足。')

    new('目前證據支持到哪裡？下一個反證是什麼？','EVIDENCE CHECK',subtitle='「支持」限定目前資料與協定；不把觀察、機制與下游因果混在一起。',source='Six-clip audit + P0–P3 + 2026-09-17 offline diagnostics',note='此表是整場核心。第一支持樣本差但不是materialcausality。第二需sameobjects lowhighdeform matchedorcontrolledsimulation。第三alreadyfalsifiesentirelycorrespondence說法但不能量fraction causal。第四nuancedmethodroles。第五 literature mechanism teacher bias preserved possible. 第六actualtrainingrequired。')
    table(['主張','判斷','補什麼證據'],[
        ['Deformable clips 較難','支持這六片；敏感度分析仍有差','配對難度、獨立場景'],
        ['原因就是 deformation','尚未隔離','控制遮擋／紋理／速度／尺寸'],
        ['全是 correspondence 問題','不支持；geometry 介入有效','固定 depth 後測材料身分'],
        ['TrackDeform3D 能解決','不支持全面成立','材料 EPE＋PCK＋coverage'],
        ['錯誤 traces 會影響模型','有機制與文獻線索','乾淨／原始 targets 的對照'],
        ['已是 μ₀ 主要瓶頸','尚未驗證','同資料／預算的訓練介入']], [4.05,4.13,3.97],y=2.2,rh=.55,fs=15.1)
    takeaway('論文主張應聚焦「特定系統性 trace 偏差及其影響」，不是泛稱 deformable 比較難。')

    new('三個核心問題：什麼結果能支持下一個方法？','PROBLEM STATEMENTS',subtitle='先以不訓練的 refinement 建立優勢，再決定要改 teacher 還是 world-model loss。',source='Proposals grounded in depth / material-identity interventions; novelty not established',note='A可靠2D固定reprojection而separate2d/depthconfidence，boundary/depthinvalid mask，occlusion不用visibledepth。B材料persistentgraph notdynamicEuclideanNN，多層貼近不能合併，cloth approximateinextensible允許bending nonuniformstretch。Cweightedbasisfit和loss partialtargets，保留difficulty與coverage，不全丟hardexamples。A與B核心組合可叫material-consistent uncertainty-awaretrace但還未novel。不得僅以smoothness/Chamfer宣稱好。')
    card('P1．幾何如何不破壞對應？','候選：分開 2D／depth confidence\n固定可靠對應，修正深度與初始化\n\n要贏：bounded nearest lifting\n反證：僅 reprojection 變好',.6,2.35,4.0,3.55)
    card('P2．材料身分如何維持？','候選：外觀身分＋持續材料 graph\n保留有效 prior，允許彎折／伸縮\n\n要贏：TrackDeform／CoW＋lift\n反證：形狀好、材料 EPE 不變',4.77,2.35,3.95,3.55,BLUE)
    card('P3．哪種 label 偏差有害？','候選：部分可靠 targets／加權 fit\n區分隨機抖動與身分跳換\n\n要證明：forecasting 有改善\n反證：labels 改善卻無模型收益',8.89,2.35,3.84,3.55,AMBER)
    takeaway('成功標準：材料點更準、困難案例未被排除，且改善能傳到 forecasting。')

    new('下一輪先不 training：用三個測試區分剩餘原因','NEXT EXPERIMENTS / PROPOSED',subtitle='目前結果不足以把 deformation、label noise 與 model bias 合成同一個瓶頸。',source='New proposals; not executed. Existing development clips must not become a claimed held-out test.',note='①samecloth平移vs折疊是一個可操作比較，但occlusionstillcorrelates；existingmeshes可生成controlledrender rigidcounterfactual+samecameras/texture，明標synthetic，strongfoldrealvalidset external。②refitwithmoreD andfreezeWM oraclehistory只能inputrobustness，GTcleanrigiditypenalty在normalizedanchorcontrolspace，對rigidrotation也stress測試，不直接以nonzero證明harm。③depthrefine start simpleboundednearestvalid distance constraint，independentscene selectthreshold，comparevisible hidden separate. Must state hypothesis fails criterion.')
    table(['問題','實驗／固定項','哪個結果會改變研究方向'],[
        ['變形有額外影響嗎？','同物體低／高變形；匹配可見性與速度','控制難度後 gap 消失 → 改查遮擋／紋理'],
        ['模型約束是否排斥正確變形？','乾淨 targets 的 spline／rigidity 壓力測試','GT 可表達且 penalty 不異常 → 不先改表示'],
        ['更好幾何能救 3D tails 嗎？','同 2D tracks＋不同 depth refinement','只降 reprojection 不降材料 EPE → 拒絕改法']], [3.0,4.9,4.25],y=2.42,rh=.95,fs=16)
    takeaway('新增獨立場景後再鎖定方法；避免把兩個 DOT 開發場景反覆最佳化成「測試集」。')

    new('最終必須接回 forecasting：最小因果驗證','DISCUSSION / DECISION',subtitle='這一步需要小規模訓練；不必先重做完整 pretraining，也不能以 tracker 分數代替。',source='Proposed labels × regularization intervention; no world-model training has been run',note='同影片captionquerieshistoryinitialweightsstepsseedsbudget有效supervision數一致，初輪只換futuretargets。2x2 labelsoriginalcorrected vsrigidityorigoff/adaptive。語言conditionwithoutactionsfuture多模態，用properdistributionmetrics或fixedSbestofS+coverage，不用平滑就當准。HeldoutGT按sceneobject切分。M3>M1說currentrecipe labelbottleneck，不表示所有WMhardupperbound；M2改善+rigid不退化支援adaptiveprior；M4interaction要多seedspaired。沒有signal先查不足noise/optimization/representation；smallfinetune不證明pretrain ceiling。Action expert讀tracefeatures，重訓samebudgetAE不是塞oraclecoords。')
    table(['相同資料／初始化／預算','原 rigidity','關閉／調整 rigidity'],[
        ['原始 trace labels','M1：baseline','M2：模型約束效應'],
        ['改善 trace labels','M3：label 品質效應','M4：兩者交互作用']], [5.6,3.2,3.35],y=2.4,rh=.75,fs=18)
    text('M3−M1：label 品質效應；M2−M1：約束效應。\n交互作用看 (M4−M3)−(M2−M1)，以多 seeds 估不確定性。',.77,4.78,11.8,.9,20)
    takeaway('本次討論要決定：先投入 P1 幾何可信度或 P2 材料身分；P3 以因果結果決定。')

    # Appendices: only relevant supporting material.
    new('附錄 A｜完整六片數值與敏感度','BACKUP / 2D',source='common_metrics.json  |  review/six_clip_sensitivity.json',note='LOO range是descriptive extremes，不是95%CI。單次從任何一組移除一片，其餘全保留。只有六clips singleannotator，人為標點誤差可能影響1px。')
    rows=[];ss={r['method']:r for r in SENS['group_sensitivity']}
    for m in ORDER:
        if m not in ss:
            dd=np.array([METHODS[m]['per_clip'][c]['delta_avg'] for c in CLIPS[:3]]);rr=np.array([METHODS[m]['per_clip'][c]['delta_avg'] for c in CLIPS[3:]]);gg=[rr.mean()-np.delete(dd,i).mean() for i in range(3)]+[np.delete(rr,i).mean()-dd.mean() for i in range(3)];ss[m]={'leave_one_out_gap_range_pp':[100*min(gg),100*max(gg)]}
        d=METHODS[m]['group_macro']['deformable'];r=METHODS[m]['group_macro']['rigid'];lo,hi=ss[m]['leave_one_out_gap_range_pp'];rows.append([LABEL[m].replace('VGGT + ',''),f"{100*d['delta_avg']:.2f} / {100*d['average_jaccard']:.2f}",f"{100*r['delta_avg']:.2f} / {100*r['average_jaccard']:.2f}",f'{lo:.1f}–{hi:.1f}'])
    table(['方法','Deform. δ / AJ (%)','Rigid δ / AJ (%)','LOO gap (pp)'],rows,[4.0,2.9,2.9,2.35],y=2.3,rh=.53,fs=15.4)
    takeaway('模型判不可見仍評位置；所有原五種設定的六片位置 missing rate 為 0。')

    new('低頻率不是所有 deformable 場景的共同原因','FREQUENCY / MATCHED TIMESTAMPS',subtitle='同 19 個 DOT source timestamps；stride 不是 physical FPS。',source='phase2/dot_results.json  |  First-batch sensor-frequency matched timestamps',note='官方Tshirt名義30→5FPS edgeRMSE1.947→7.688mm，fabric2.243→2.299。DOTmaterial TD1.613→1.625/C051.763→1.827，沒collapse。兩者資料、geometry、指標不同，不能矛盾解釋。頻率仍可能在更快強fold受影響；這裡只排除一刀切。')
    picture(freq_chart(),.6,2.25,12.0,3.52)
    takeaway('T-shirt 30→5 Hz：edge RMSE 1.95→7.69 mm；DOT 未見同樣崩潰。取決於動作與指標。')

    new('附錄 B｜資料有效性與幾何公平性','BACKUP / VALIDITY',source='phase2/dot_gate.json  |  phase2/PROTOCOL.md  |  scripts/run_dot_phase2_gpu.py',note='DOT接受C01/C05，其他8scene出現imagecoordinate mismatch，不默默乘.5或2修過gate。C01TXT×2=PLY在all120frames驗證，metricunitsunknown。TAPIPdepth/querynormalize firstpositivemedian後reverse，不能直接用其內部normalizedunits和TD比較。All/Co strictbilinear native612x512, TAP512x416 boundaryaware, sameRGBquery/sourceids butnativearchitecture differs。')
    card('DOT gate','10 場景檢查，只有 C01／C05 通過\n相機重投影、座標尺度、mesh 拓樸\n\nDepth／mask 由 reference mesh 產生\n不等同一般 noisy RGB-D input',.6,2.35,6.0,3.55)
    card('公平比較邊界','相同初始 nodes／材料 reference\nTrackDeform 額外使用 mask／topology\nTAPIP3D 有自己的解析度與正規化\n\n輸入與 architecture 的差異仍須保留',6.8,2.35,5.93,3.55,AMBER)
    takeaway('最終泛化主張需要新的、校正可靠的場景；目前兩片只能作機制開發。')

    new('附錄 C｜Coverage 會改變 EPE 排名','BACKUP / 3D METRICS',source='phase2/dot_results.json  |  Same four-method finite intersection is secondary only',note='共同點保留C01約90.8%、C0591.7%。GT2Dlowercoverage因fixedbilinear sampling holes。RawEPEunitsPLY且scenescales不保證同metric，禁止pool。')
    rows=[]
    for sc in ['C01','C05']:
        for m in ['official','tapip3d','alltracker','cotracker3_online']:
            v=dot(sc,m)['results'];rows.append([sc,LABEL[m],f"{v['visible']['epe_mean']:.3f}",f"{100*v['visible']['finite_fraction']:.1f}%",f"{v['shared_finite_visible']['epe_mean']:.3f}"])
    table(['Scene','方法','有效點 EPE','Coverage','共同點 EPE'],rows,[1.0,3.5,2.6,2.5,2.55],y=2.14,rh=.43,fs=14.4)
    takeaway('共同點結果用來查排名來源；不能用它取代把缺失算失敗的完整集合 PCK。')

    new('附錄 D｜GT 初始化不是可部署結果；統計也要按來源分組','BACKUP / DEPTH',source='phase2/depth_summary.json  |  phase2/depth_paired.json',note='20clips由8group推bootstrap，groupsavg與equalclipavg不同，不把CI套在macro point estimate。估計depthfirstframescale以reference校準，非完全unprivilegedmonocular。InitialGT+estimated2D下降，inputgeometryconsistent重要，不能說initialGT alwaysrescue。對角線不拿跨data比較。')
    card('保留負結果','Estimated depth：\n原初始化 δ 86.07%\nGT 3D 初始化 δ 66.39%\n\n正確起點與後續錯誤幾何可能不一致。',.6,2.38,5.96,3.45,AMBER)
    card('保留統計邊界','Native edge-aware − AllTracker\n來源組平均差：+0.71 pp\n探索 95% 區間：−0.96 至 +2.17 pp\n\n不支持宣稱優越，也不證明等效。',6.76,2.38,5.96,3.45,BLUE)
    takeaway('表中的全片平均與 source-group bootstrap 使用不同加權；不要混成同一估計量。')

    new('附錄 E｜B-spline 診斷協定與限制','BACKUP / NEW ANALYSIS',source='review/PROTOCOL.md  |  scripts/analyze_progress_review.py  |  spline_diagnostic.json',note='Unregularizedaxisindependentlstsq對任何固定axis尺度等價，故不用不明DOT公尺normalizer強行metric。uvprojectionlinearbackconversiondepthnonlinear但所有fit一致。Weightedbasis可rankdeficient需fullrank，finiteanchor不足不fit，失敗不dropfromPCK。TeacherfitneverGTvalues;GTvalidmaskonlyevaluation。Forecast32frames不是mu0arc-lengthsemanticnormalizedhorizon，必須標approx。')
    rows=[]
    for sc in ['C01','C05']:
        for d in [4,7,10]:
            r=next(r for r in SPLINE if r['scene']==sc and r['method']=='reference' and r['n_ctrl']==d);rows.append([sc,str(d),f"{r['fitted_full']['mean']:.4f}",f"{r['fitted_full']['mean_pct_diagonal']:.4f}%"])
    table(['Scene','控制點 D','GT fitting EPE ↓','占初始對角線'],rows,[2.0,2.5,3.85,3.8],y=2.17,rh=.47,fs=16)
    text('H=32；anchors=0/32/64；masked least squares；沒有 clipping／retiming／訓練。',.72,5.74,11.9,.37,15.2,False,MUTED)
    takeaway('只能量這兩片的表示損失與平滑效果；不能宣稱 B-spline 對所有變形都沒有瓶頸。')

    new('附錄 F｜哪些 world models 與這個問題直接相關？','RELATED WORK / SCOPE',source='Primary sources verified 2026-09-17; full links in speaker notes and SOURCES.md',note='https://arxiv.org/abs/2606.13769 mu0explicittraces limitations noisyperception, mainablationsrigidityoverallbenefit. https://arxiv.org/abs/2511.21690 TraceGentraces. https://arxiv.org/html/2601.03782v1 A6.4 authorsqualitativerealonlystaticcontact attributed annotationnoise, notcausality. https://arxiv.org/abs/2506.23126 ParticleFormer hybridpointcloudloss no dense correspondence. Mu0rigidityoperatesnormalizedanchorcontrolspace localcode1683 notphysicalXYZproof, coefficients andoverallbenefit do not assume harm. No broadallWMclaim.')
    table(['模型／方向','與 tracking 的關係','對本研究的意義'],[
        ['μ₀ / TraceGen','自動 traces 直接成為學習目標','最適合做 label-quality intervention'],
        ['PointWorld','3D flow；幾何／軌跡資料','作者報告 annotation noise 的行為線索'],
        ['ParticleFormer','點雲重建，不要求 dense correspondence','提醒：不是所有 WM 都依賴同一種 labels'],
        ['μ₀ rigidity loss','同 cluster、normalized control-point space','整體消融有益；deformable 是否例外待測']], [2.6,4.8,4.75],y=2.38,rh=.76,fs=15.3)
    takeaway('「追蹤較差」到「模型能力受限」仍缺直接介入；文獻線索不能取代實驗。')

    new('附錄 H｜材料點與預測疊圖：先看同一張 reference','VISUAL EVIDENCE',subtitle='DOT C01／C05，最後一幀；綠色為 GT、紅色為預測。完整影片在交付資料夾。',source='assets/{C01,C05}_comparison_h264.mp4; six methods, same material queries',note='畫面僅供視覺例子，不以某一張漂亮/失敗poster替代整段quantitative結果。選最後frame是固定規則，不挑最大errorframe。每張六panel順序official,no_corner,All,Co,TAP,static，圖中文字較小，完整影片可開。GTderiveddepthmetadata詳見主結果。')
    for i,sc in enumerate(['C01','C05']):
        text(sc,.62+i*6.23,2.25,5.9,.35,20,True,TEAL);picture(ASSETS/f'{sc}_comparison_last.jpg',.6+i*6.23,2.85,6.02,2.7)
    takeaway('完整影片與 3D viewer 是檢視工具；材料 EPE／PCK／coverage 才是量化結論依據。')


def save():
    clean_notes=json.loads((DOC/'speaker_notes_by_title_zh_TW.json').read_text())
    for sl,c in zip(prs.slides,contents):
        note=clean_notes.get(c['title'],c['notes'])
        c['notes']=note
        sl.notes_slide.notes_text_frame.text=note+'\n\nSources / provenance:\n'+c['source']
    # Embed the already-validated H.264 examples; PDF remains a static preview.
    video_slide=prs.slides[-1]
    for j,sc in enumerate(['C01','C05']):
        vp=ASSETS/f'{sc}_comparison_h264.mp4';poster=ASSETS/f'{sc}_comparison_last.jpg'
        assert vp.exists(), 'Run scripts/prepare_review_media.py before building the final deck'
        im=Image.open(poster);ratio=min(6.02/im.width,2.7/im.height);w,h=im.width*ratio,im.height*ratio
        x=.6+j*6.23+(6.02-w)/2;y=2.85+(2.7-h)/2
        video_slide.shapes.add_movie(str(vp),Inches(x),Inches(y),Inches(w),Inches(h),poster_frame_image=str(poster),mime_type='video/mp4')
    out=DEST/'Deformable_Tracking_PhD_Progress_zh_TW.pptx';prs.save(out)
    for i,im in enumerate(slides,1):im.save(PREV/f'slide_{i:02d}.png')
    slides[0].save(DEST/'Deformable_Tracking_PhD_Progress_zh_TW_Preview.pdf','PDF',save_all=True,append_images=slides[1:],resolution=S)
    thumbs=[]
    for i,im in enumerate(slides,1):
        t=im.copy();t.thumbnail((640,360));thumbs.append(t)
    sheet=Image.new('RGB',(640*3,390*math.ceil(len(thumbs)/3)),rgb('DCE4E8'));sd=ImageDraw.Draw(sheet)
    for i,im in enumerate(thumbs):sheet.paste(im,((i%3)*640,(i//3)*390));sd.text(((i%3)*640+8,(i//3)*390+362),f'{i+1:02d}',fill='black')
    sheet.save(DEST/'contact_sheet.jpg',quality=90)
    md=['# PhD progress presentation: speaker notes','', '28 core slides + 8 backup slides. Traditional Chinese, editable PPTX text/diagrams. PDF is a static same-layout preview, not native Office rendering.','']
    for i,c in enumerate(contents,1):
        md += [f"## {i:02d}. {c['title']}",'',*c['text'][2:-2],'','**Speaker notes**','',c['notes'],'','**Sources**','',c['source'],'']
    (DOC/'SLIDE_NOTES_zh_TW.md').write_text('\n\n'.join(md).rstrip()+'\n');(DEST/'SLIDE_NOTES_zh_TW.md').write_text('\n\n'.join(md).rstrip()+'\n')
    datafiles=['results/common_metrics.json','docs/experiments/2026-09-16-phase2/depth_summary.json','docs/experiments/2026-09-16-phase2/dot_results.json','docs/experiments/2026-09-17-review/six_clip_sensitivity.json','docs/experiments/2026-09-17-review/spline_diagnostic.json']
    datafiles += ['docs/experiments/2026-09-17-review/'+n for n in ['extended_dot_results.json','surface_identity_diagnostic.json','cowtracker_six_clip.json','annotation_events.json','depth_strata.json','lifting_coverage.json']]
    provenance={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in datafiles};(DOC/'slide_provenance.json').write_text(json.dumps(provenance,indent=2))
    assert len(Presentation(out).slides)==len(contents)
    with zipfile.ZipFile(out) as z:assert z.testzip() is None;assert len([n for n in z.namelist() if re.fullmatch(r'ppt/notesSlides/notesSlide\d+.xml',n)])==len(contents)
    validation={'slides':len(contents),'core':28,'appendix':8,'pptx_reopens':True,'zip_valid':True,'text_boxes_checked':len(layout),'notes_all_slides':True,'native_office_rendering':False,'pdf':'Same-layout preview; not native Office export','new_training':False,'embedded_h264_videos':2}
    (DOC/'presentation_validation.json').write_text(json.dumps(validation,indent=2));(DEST/'presentation_validation.json').write_text(json.dumps(validation,indent=2));(DEST/'layout.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2))
    page=['<!doctype html><meta charset="utf-8"><title>PhD Progress / Tracking</title><style>body{font:18px system-ui;background:#eaf0f3;max-width:1280px;margin:30px auto;color:#162d3b}img{width:100%;background:white;margin:12px 0}details{background:white;padding:14px}a{color:#087f83}section{margin:30px 0}</style><h1>Deformable Tracking — PhD 進度討論</h1><p>28 頁核心＋8 頁附錄。PDF／網頁是同版面預覽，非 Office 原生渲染。</p><a href="'+out.name+'">下載 PowerPoint</a> · <a href="Deformable_Tracking_PhD_Progress_zh_TW_Preview.pdf">PDF 預覽</a> · <a href="SLIDE_NOTES_zh_TW.md">講者備註</a>']
    for i,c in enumerate(contents,1):page.append(f'<section id="s{i}"><h2>{i:02d} {html.escape(c["title"])}</h2><img src="previews/slide_{i:02d}.png"><details><summary>講者備註與來源</summary><p>{html.escape(c["notes"])}</p><p>{html.escape(c["source"])}</p></details></section>')
    page += ['<video controls preload="metadata" style="width:48%" src="assets/'+sc+'_comparison_h264.mp4"></video>' for sc in ['C01','C05']]
    page.append('<h2>新增 CoWTracker：六片人工 GT 疊圖</h2><ul>'+''.join(f'<li><a href="../review_20260917/{c}/cowtracker/review.html">{c}</a></li>' for c in CLIPS)+'</ul>')
    page.append('<h2>完整影片與3D viewer</h2><p><a href="../3d_audit_phase2/index.html">Phase 2 影片與互動3D</a> · <a href="../audit_6clips.html">真實六片比較</a></p>');(DEST/'index.html').write_text('\n'.join(page))
    print(json.dumps(validation,indent=2));print(out)

def extend_and_reorder():
    global slides,contents,layout,slide,canvas,draw
    new('為什麼 2D tracker 在我們的標註上更好？','機制 / 已支持與待驗證',subtitle='2D 評估獎勵像素 correspondence；3D tracker 的幾何錯誤也可能改變它追到的位置。',source='Six-clip scores; LSFO fixed-query depth interventions; SpatialTrackerV2 Sec. 4.3',note='我們已支持兩件事：AllTracker 比 continuous TAPIP3D 的 deformable 宏平均高 13.85 百分點；同一 TAPIP3D 換 depth 處理與初始化，投影位置分數也會改變。因此不能把差距全部歸因於 learned correspondence。直接 2D 路線避免把 depth/pose 誤差送回匹配，但 lifting 仍有幾何風險。高解析度、多資料、時間 context 與遮擋訓練都是合理候選，目前沒有各自隔離。SpatialTrackerV2 自身的 2D/3D branch 消融提供外部機制線索，不能替代本地控制實驗。')
    card('有本地介入證據','TAPIP3D 的 2D 投影分數\n會隨 depth／初始化改變。\n\nRGB tracker 不受這條\n幾何回饋路徑影響。',.6,2.35,3.97,3.5)
    card('有表現差異，原因未分離','All − continuous TAPIP3D\nDeformable：+13.85 pp\nRigid：+2.84 pp\n\n是系統比較，不是架構消融。',4.75,2.35,3.97,3.5,BLUE)
    card('尚待控制的候選','細節解析度／紋理辨識\n訓練資料與真實域 transfer\n時間 context／遮擋後重辨認\n\n不能只從模型描述判定原因。',8.90,2.35,3.83,3.5,AMBER)
    takeaway('CoW δ 38.14 > All 35.55%，但 AJ 26.54 < 27.22%；位置與可用性仍要分開看。')

    new('新診斷：剩餘誤差主要沿著布面，而非離開布面','材料身分 / 2026-09-17',subtitle='同一批 GT 可見且輸出有效的點；用當前 GT triangle normal 分解 3D error。',source='review/surface_identity_diagnostic.json; fixed material binding; two DOT development scenes',note='令 e=預測−GT、n=GT 當前三角面的單位法向量，法向誤差為(e·n)n，切向誤差為 e−(e·n)n。表列切向平方誤差能量占比，不是錯誤點比例。最近 mesh 表面距離是另一個獨立數值。TrackDeform3D 的 residual 幾乎切向，支持 surface consistency 不足以限制材料身分。2D lifting 使用同一 reference surface，因此其表面誤差小有建構上的原因。GT 曲面局部切平面不等於真正 geodesic；此結論不推廣到強折疊／遮擋。')
    rows=[]
    for sc in ['C01','C05']:
        for m in ['official','tapip3d','alltracker']:
            r=next(r for r in SURFACE['decomposition'] if r['scene']==sc and r['method']==m)
            rows.append([sc,LABEL[m],f"{r['material_epe']:.3f}",f"{r['nearest_mesh_distance_mean']:.3f}",f"{100*r['tangent_squared_energy_fraction']:.1f}%"])
    table(['Scene','方法','材料 EPE ↓','距離表面 ↓','切向能量占比'],rows,[.85,3.0,2.35,2.65,3.3],y=2.15,rh=.50,fs=15.3)
    text('e⊥ = (e·n)n；e∥ = e − e⊥；占比 = Σ||e∥||² / Σ||e||²。距離單位均為 PLY。',.76,5.89,11.85,.31,13.3,False,MUTED)
    takeaway('表面可以估對，但材料點仍追錯；接下來要增加沿表面辨識身分的資訊。')

    new('新消融：邊長 prior 確實幫助材料點，但仍非充分條件','TrackDeform3D / EDGE FORCE',subtitle='初始化相同；只在後續 tracking 把 edge_weight 0.5 → 0，保留 anchors／surface projection。',source='review/extended_dot_results.json; scripts/run_review_edge_ablation.py; no parameter tuning',note='這是事前寫入協定的單一干預。原方法與 edge force=0 使用相同種子、初始化、深度、mask、迭代數與輪廓 anchors。Edge RMSE 是預測鄰接邊長相對初始 graph 邊長的均方根，並列 full-visible material EPE。關閉 edge force 後二者都惡化，支持此 prior 不只使自己的評分目標變好，也對材料追蹤有用。不能因此認為固定邊長適用於拉伸布或大彎曲；DOT 的兩個短場景不足以驗證那點。')
    rows=[]
    for sc in ['C01','C05']:
        for m in ['official','no_edge_force']:
            r=next(r for r in EXT if r['scene']==sc and r['stride']==1 and r['method']==m)
            rows.append([sc,'原方法' if m=='official' else 'edge force = 0',f"{r['edge_rest_rmse']:.3f}",f"{r['results']['visible']['epe_mean']:.3f}",f"{100*r['results']['visible']['relative_pck']['0.02']:.1f}%"])
    table(['Scene','介入','Edge RMSE ↓','材料 EPE ↓','材料 PCK₂% ↑'],rows,[.85,3.5,2.5,2.5,2.8],y=2.30,rh=.64,fs=16)
    text('同時看 prior 自己的目標與獨立材料 GT，才能知道改善是否超出形狀一致性。',.77,5.74,11.85,.4,16.2)
    takeaway('可取的方向是「外觀身分＋結構 prior」；不是直接取消幾何約束。')

    new('頻率、吞吐量與延遲：需要分開回答','RUNTIME / SCOPE',subtitle='Input stride 測量追蹤對較大幀間位移的耐受性；processing FPS 測量執行成本。',source='Per-run JSON timings; CPU core vs GPU forward are not a controlled hardware race',note='Processing FPS=T/同步量測秒數；第一次 forward 包含在內，模型載入通常不含於 core。CPU tracker 計時包含初始化且不含 loading/segmentation；神經模型 GPU 計時含自己的前處理程度不同。因此只報部署成本，不作公平算法速度排行。離線或滑窗方法能看未來影格，即使吞吐量大於來源 FPS，仍可能有等待延遲。所有方法都尚未做同機同解析度的 steady-state 或 camera-to-output latency 測量。DOT source FPS 未確認，只報 stride。')
    rows=[]
    for m in ['official','tapip3d','alltracker','cotracker3_online','cowtracker','spatracker_v2']:
        rr=[r for r in EXT if r['method']==m and r['stride']==1 and r['processing_fps'] is not None]
        value='／'.join(f"{r['processing_fps']:.2f}" for r in rr) if rr else '無可比 core 計時'
        hardware=rr[0]['gpu'].replace('NVIDIA ','').replace('Tesla V100-PCIE-16GB','V100 16GB') if rr else 'L40S'
        rows.append([LABEL[m],value,hardware,'逐幀' if m=='official' else 'window／offline'])
    table(['方法','C01／C05 core FPS','執行硬體','時間資訊'],rows,[3.45,3.25,2.65,2.8],y=2.18,rh=.50,fs=14.8)
    text('本次未測相同硬體的 steady-state latency；不同算量、解析度與時間視野不能混排。',.75,5.87,11.9,.35,14.1,False,MUTED)
    takeaway('離線 label 製作重視 throughput；線上控制還需 context 等待＋端到端 latency。')

    new('六種方法：哪些資訊可用，哪些能力已有證據？','ONE-PAGE COMPARISON',subtitle='實：DOT PCK₂%，取整數（C01／C05）；箭頭：strict→bounded lifting。文：原論文。',source='METHOD_COMPARISON.md + local six-clip / DOT / intervention results; no universal ranking',note='六個比較角度由使用者指定。表中的無 topology 是無顯式材料／物體連接圖，不是否認模型學到隱式空間先驗。Visibility head 不代表能重辨認布料材料點。TrackDeform3D 核心不用訓練，但需 RGB-D、mask、graph，且論文假設不遮擋。TAPIP3D 的 Kubric tracker 繼承 CoTracker3 encoder pretraining；CoW 的 Kubric-only 也不排除 VGGT backbone pretraining。SpatialTrackerV2 的 17 datasets 不是全部都提供材料 GT。數據實測欄只摘要本地證據，不混不同 paper leaderboard。Sources: https://arxiv.org/html/2603.17068v2 ; https://arxiv.org/html/2504.14717v1 ; https://arxiv.org/html/2507.12462v1 ; https://arxiv.org/html/2410.11831v1 ; https://arxiv.org/html/2506.07310v1 ; https://cowtracker.github.io/ .')
    rows=[
        ['TrackDeform3D','warm start\n幾何投影','RGB-D＋mask\n表面約束','graph／邊長\nanchors','文：假設\n全程可觀測','實：prior 有效\n仍有切向漂移','核心免訓練'],
        ['TAPIP3D','3D feature\nmatching','外部 depth\n＋camera','無材料圖','visibility\n非布料專用','實：幾何修正\n可救回表現','Kubric＋\nCo3 encoder'],
        ['SpatialV2','2D／3D\n分支互動','joint depth\npose／tracks','無材料圖','visibility\n＋動靜判斷','文：幾何弱例\n實：DOT 對照','17 datasets\n混合監督'],
        ['CoTracker3','joint sparse\n2D matching','外部 lifting','無材料圖','文：跨點資訊\n改善遮擋追蹤','實：2D 競爭力\n3D 看 coverage','Kubric＋\nreal pseudo'],
        ['AllTracker','dense flow\ncost volume','外部 lifting','無材料圖','visibility\n＋confidence','實：原五方法\ncloth 2D 領先','Kubric＋\ntrack／flow'],
        ['CoWTracker','dense warp\n無 cost volume','外部 lifting\nVGGT 特徵','無材料圖','visibility\n＋confidence','實：新增六片\n＋DOT 測試','Kubric＋\nVGGT 預訓練']]
    for row,m in zip(rows,['official','tapip3d','spatracker_v2','cotracker3_online','alltracker','cowtracker']):
        vv=[next((r for r in EXT if r['scene']==sc and r['stride']==1 and r['method']==m),None) for sc in ['C01','C05']]
        if all(vv):row[5]='實：PCK '+ '/'.join(f"{100*r['results']['visible']['relative_pck']['0.02']:.0f}" for r in vv)+'\n'+{'official':'prior 有益，仍偏移','tapip3d':'geometry 敏感','spatracker_v2':'2D／3D 不一致*','cotracker3_online':'lifting 有缺失','alltracker':'2D 有競爭力','cowtracker':'低 EPE／邊界缺失'}[m]
    lifting=json.loads((DOC/'lifting_coverage.json').read_text())
    for row,m in zip(rows,['official','tapip3d','spatracker_v2','cotracker3_online','alltracker','cowtracker']):
        if m in ['cotracker3_online','alltracker','cowtracker']:
            bounds=[next(r for r in lifting if r['scene']==sc and r['method']==m and r['stride']==1 and r['lifting']=='bounded_nearest_valid')['results']['relative_pck']['0.02'] for sc in ['C01','C05']]
            row[5]=row[5].replace('\n','→'+'/'.join(f'{100*v:.0f}' for v in bounds)+'\n',1)
    for row in rows:row[5]=row[5].replace('實：PCK ','實：')
    table(['Method','Correspond.','3D geometry','Topology','Occlusion','Deformable','Training'],rows,[1.77,1.82,1.8,1.42,1.75,2.02,1.57],y=2.0,rh=.56,fs=11.8)
    text('* SpatialV2：supplied-geometry mode，初始 3D 已有偏差；非完整 monocular pipeline 排名。',.73,6.01,11.9,.21,10.6,False,MUTED)
    takeaway('共同缺口：可見表面、局部形狀與長期材料身分之間，仍缺可靠的一致性判準。')

    new('回到 world model：需要哪一種「正確」？','SUPERVISION REQUIREMENTS',subtitle='對 trace forecasting，低像素誤差只是起點；shape-only 模型的需求可能不同。',source='μ₀ / TraceGen trace supervision; local material/surface/spline diagnostics; proposals clearly separated',note='Trace forecasting 若把第 i 條 trace 當成同一物理點的未來，identity swap 會把不同材料點的運動串成錯誤訓練目標。3D depth 偏差可能扭曲接觸與相對位置；長時跳點經 spline 後還可能變成平滑但錯誤運動。並非所有 world models 都需要 dense material correspondence，例如 point-set reconstruction 可以使用 permutation-invariant loss。應先依下游目標決定 label 欄位。離線 teacher 使用未來影格是允許的，但 world-model history 必須遵守推論時可觀測性，避免資料洩漏。')
    table(['需求','為什麼與 forecasting 有關','本次證據／仍缺什麼'],[
        ['材料身分跨時間一致','避免把兩個物理點串成一條目標','DOT：表面準不保證材料準'],
        ['幾何／接觸相對位置可靠','避免深度偏差改變動作結果','Depth：2D 對仍有 3D tails'],
        ['標明不可觀測與不確定性','遮擋不能拿前景 surface 當 label','本次沒有強遮擋材料 GT'],
        ['表示能保留重要運動','平滑不能代替正確 supervision','Spline：teacher 偏差仍保留']], [3.1,4.45,4.6],y=2.26,rh=.75,fs=15.6)
    takeaway('目標：可信、身分一致且保留困難動作的 traces；是否改善模型能力仍需訓練介入。')

    new('SpatialTrackerV2：2D 對得上，不代表 3D 分支一致','新增比較 / 分支診斷',subtitle='同一 checkpoint／reference geometry／初始 query；比較 native 3D 與 native 2D＋共同 depth lifting。',source='review/extended_dot_results.json; supplied-geometry mode, fixed camera, window 60; not full monocular evaluation',note='這是本地記錄設定下的結果，不代表完整 monocular pipeline 的一般能力。官方 API 提供同一初始 t/u/v/z，但 3D 分支未硬性保持初始位置；第一幀就有 XYZ 偏差。檢查 camera 是 identity、intrinsics 與輸入一致，camera-to-world 轉換遵循官方 app.py。原生 2D 和投影後 2D 必須分別計分。Native 2D lifting 與原生 3D 的缺失率不同，因此表列完整分母 PCK 與 coverage。加入 valid-depth mask 的八組 follow-up 是 bitwise no-op，因原分支本來就計算 depth-valid ROI；不把此 no-op 解釋成 mask 不重要。更強結論需要不同場景、設定與 release parity 測試。')
    rows=[]
    for sc in ['C01','C05']:
        r=next(r for r in EXT if r['scene']==sc and r['method']=='spatracker_v2' and r['stride']==1)['results']
        for key,label in [('visible','Native 3D'),('native_2d_lifted','Native 2D + lift')]:
            v=r[key];rows.append([sc,label,f"{v['epe_mean']:.2f}",f"{100*v['relative_pck']['0.02']:.1f}%",f"{100*v['finite_fraction']:.1f}%"])
    table(['Scene','輸出路徑','材料 EPE ↓','PCK₂% ↑','Coverage'],rows,[.9,4.2,2.35,2.35,2.35],y=2.22,rh=.65,fs=16)
    text('3D query frame 已有偏差；native 2D EPE 僅 1.70／0.95 px@256，投影後為 10.83／20.08。',.74,5.78,11.9,.37,14.9,False,MUTED)
    takeaway('這裡的失敗集中在 3D 輸出一致性；不能用「correspondence 差」概括整個模型。')

    new('附錄 G｜遮擋有多少證據？目前不能作公平類別排名','OCCLUSION / SAMPLE AUDIT',subtitle='只計「前次明確隱藏標註 → 本次可見」；不推測未標影格，也不把間隔當恢復時間。',source='review/annotation_events.json; single-annotator sparse reference; DOT visibility gate',note='逐點依時間讀取原標註。遇 ambiguous 或缺 visibility label 就重置前態，避免把未知段強行連接。只在 post-query 可見且有位置樣本，辨認前一個有效標註是否 hidden/out-of-frame。這不是準確的遮擋結束時間，也不衡量 latency。三個 deformable 共22個、rigid共3個轉換樣本；樣本來自同一少數影片，不能當25個獨立實驗。DOT C01/C05 幾乎全可見，故不支援強 self-occlusion 評估。後續應加入有物理點 GT 的遮擋/重現案例，分開 visibility classification、hidden localization、re-identification 三個任務。')
    table(['影片','隱藏後可見樣本','其他可見樣本'],[
        [c['clip'].replace('aloha_high_ep000_5to10','ALOHA tissue').replace('youtube_','').replace('rigid_',''),str(c['counts']['after_hidden_annotation']),str(c['counts']['other_visible'])] for c in json.loads((DOC/'annotation_events.json').read_text())['clips']], [5.75,3.2,3.2],y=2.16,rh=.50,fs=16)
    text('DOT 的兩個短場景幾乎全可見；visibility head／一般 OA 也不能補上這個證據缺口。',.74,5.88,11.9,.34,14.6,False,MUTED)
    takeaway('待測的核心問題是「重現後是否還是同一材料點」，不是只有 visible / hidden 分類。')

    new('固定 2D 軌跡，只改 lifting：3D 排名就會改變','新增介入 / COVERAGE',subtitle='同一 native depth；nearest-valid 半徑固定 1.5 px，找不到仍缺失；不移動 2D 預測、不讀材料 GT。',source='review/lifting_coverage.json; adaptive single-radius diagnostic; reference depth, nearly unoccluded DOT',note='這個控制是在 CoWTracker 有效點 EPE 很低、coverage 卻限制 PCK 後追加，必須標為 adaptive。原 strict bilinear 要求周圍深度全部有效；nearest 使用最近原生像素，bounded nearest 只在最近像素無效時，找距原2D座標1.5px內最近有效深度。始終沿原預測射線反投影，沒有移動UV或用未來材料GT挑深度。C01 CoW bounded PCK97.52%，高於原TAPIP93.20%；C05 All/Co bounded PCK100%，CoW99.91%，TAPIP99.44%。不把這兩片視為調參後的held-out test，也不宣稱單眼或遮擋時成立。它排除的是「原 strict-lift 排名只反映 correspondence 能力」的解釋。')
    rows=[]
    liftdata=json.loads((DOC/'lifting_coverage.json').read_text())
    for sc in ['C01','C05']:
        for m in ['alltracker','cowtracker']:
            vv=[next(r for r in liftdata if r['scene']==sc and r['stride']==1 and r['method']==m and r['lifting']==mode)['results'] for mode in ['strict_bilinear','nearest','bounded_nearest_valid']]
            rows.append([sc,LABEL[m],f"{100*vv[0]['relative_pck']['0.02']:.2f}",f"{100*vv[1]['relative_pck']['0.02']:.2f}",f"{100*vv[2]['relative_pck']['0.02']:.2f}",f"{vv[0]['epe_mean']:.2f}→{vv[2]['epe_mean']:.2f}"])
    table(['Scene','方法','Strict PCK','Nearest','Bounded','材料 EPE'],rows,[.85,2.7,2.05,1.85,2.1,2.6],y=2.28,rh=.64,fs=14.8)
    text('PCK 均為完整 GT 可見集合的百分比；C01 CoW coverage：92.67% → 99.93%。',.75,5.76,11.9,.37,16)
    takeaway('簡單取樣即可縮小／反轉部分差距；新方法必須超過這個 baseline，而非只贏 naïve lifting。')

    # Original slides are retained where useful; replace the older five-method table.
    original=list(range(28));newidx=list(range(28,len(slides)));assert len(newidx)==9
    order=[0,1,2,3,4,5,6,28,7,8,9,10,11,12,36,34,29,30,13,21,31,32,14,33,16,17,18,19,20,22,23,24,25,26,35,27]
    assert len(order)==36 and len(set(order))==36
    elements=list(prs.slides._sldIdLst)
    for i,e in enumerate(elements):
        prs.slides._sldIdLst.remove(e)
        if i not in order:prs.part.drop_rel(e.rId)
    for i in order:prs.slides._sldIdLst.append(elements[i])
    slides=[slides[i] for i in order];contents=[contents[i] for i in order]
    mapping={old+1:new+1 for new,old in enumerate(order)};layout=[dict(x,slide=mapping[x['slide']]) for x in layout if x['slide'] in mapping]
    for i,(sl,im,c) in enumerate(zip(prs.slides,slides,contents),1):
        # Repaint the old slide-number region and update its editable text.
        dr=ImageDraw.Draw(im);dr.rectangle((round(12.27*S),round(6.97*S),round(12.86*S),round(7.36*S)),fill=rgb(INK if i==1 else BG))
        ft=ImageFont.truetype(BOLD,24,index=3);dr.text((round(12.3*S),round(7*S)),f'{i:02d}',font=ft,fill=rgb('69D1C8' if i==1 else TEAL),anchor='lt')
        for sh in sl.shapes:
            if sh.has_text_frame and abs(sh.left/Inches(1)-12.3)<.01 and abs(sh.top/Inches(1)-7)<.01:
                sh.text_frame.paragraphs[0].runs[0].text=f'{i:02d}'


if __name__=='__main__':build();extend_and_reorder();save()
