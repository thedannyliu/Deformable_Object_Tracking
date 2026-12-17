"""Export the course's aggregate tracking tables from the frozen evaluation outputs."""
import csv
from datetime import datetime
import json
from pathlib import Path
from statistics import mean
import sys

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill

ROOT = Path('/storage/ice-shared/cs8803dml/Deformable-Tracking/results')
AUDIT = Path(__file__).resolve().parents[2]/'mu_zero_tracking_audit'
sys.path.insert(0,str(AUDIT/'scripts'))
from vr_official_metrics import score
import numpy as np

DOMAIN = ROOT/'wan_domain_comparison'
NATIVE = ROOT/'native_alltracker_matched'
ABL = ROOT/'wan_vr_ablations'
FINAL = DOMAIN/'score_25600'
REPORT = FINAL/'final_report'
OC = ROOT/'wan_vr_occlusion_trial/score_26096'
OUT = ROOT/'vr_folding_all_comparisons.xlsx'
C = ('uniform','texture')
M = ('AJ','delta_avg','OA')
wb = Workbook()
wb.remove(wb.active)


def read(path):
    return json.loads(path.read_text())


def table(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def sheet(name, columns, rows):
    ws=wb.create_sheet(name)
    ws.append(columns)
    for row in rows:
        ws.append(row)
    ws.freeze_panes='C2'
    ws.auto_filter.ref=ws.dimensions
    ws.sheet_view.showGridLines=False
    for c in ws[1]:
        c.font=Font(name='Calibri',color='FFFFFF',bold=True)
        c.fill=PatternFill('solid',fgColor='184C61')
    for i,row in enumerate(ws.iter_rows(min_row=2),2):
        for c in row:
            if i%2==0:c.fill=PatternFill('solid',fgColor='E9F3F5')
            if isinstance(c.value,float):c.number_format='0.00;[Red](0.00);0.00'
    for cells in ws.columns:
        width=max((len(str(c.value)) if not isinstance(c.value,float) else 8 for c in cells if c.value is not None), default=10)
        ws.column_dimensions[cells[0].column_letter].width=min(100,max(12,width+3))


def get_scores(rows,prefix='',scale=1):
    assert len(rows)==192 and len({r['clip'] for r in rows})==192
    groups={c:[r for r in rows if r['condition']==c] for c in C}
    assert all(len(g)==96 for g in groups.values())
    return {c:{m:scale*mean(float(r[prefix+m]) for r in g) for m in M} for c,g in groups.items()}


def score_row(model,training,step,scores,source):
    vals=[scores[c].get(m) for c in C for m in M]
    return [model,training,step,*vals,mean([scores[c]['AJ'] for c in C]),str(source.relative_to(ROOT))]


def main():
    hdr=['Model / variant','Training or setting','Step','Uniform AJ','Uniform δ avg','Uniform OA','Textured AJ','Textured δ avg','Textured OA','Mean AJ','Source under results/']
    pub=[]
    p=ROOT/'vr_ditracker_open/comparison.json'
    mapping={'cotracker3_online':'CoTracker3 online','alltracker':'AllTracker','tapnextpp':'TAPNext++','trackonr':'Track-On-R','bootstapir':'BootsTAPIR','taptrv3':'TAPTRv3 R18','DiTracker (open, offline)':'DiTracker (open, offline)'}
    for k,v in read(p)['all_systems_percent'].items():
        setting={'alltracker':'512×512 / 4 iterations','DiTracker (open, offline)':'CogVideoX-2B / 480×720 / 6 iterations'}.get(k,'Reference benchmark setting')
        pub.append(score_row(mapping[k],setting,None,v,p))
    p=REPORT/'released_alltracker_matched/paired_scores.csv'
    pub.append(score_row('AllTracker','256×256 / 3 iterations',None,get_scores(table(p)),p))
    fin=read(FINAL/'comparison.json')['summary']
    def historical(k):
        return {c:fin[c]['scores_percent'][k] for c in C}
    pub.append(score_row('Stationary, always visible','Sanity baseline',None,historical('stationary'),FINAL/'comparison.json'))
    sheet('Public and stationary',hdr,sorted(pub,key=lambda r:-r[9]))
    trained=[]
    for k,name in [('frozen','WAN frozen backbone + AllTracker'),('lora','WAN LoRA + AllTracker')]:
        trained.append(score_row(name,'Kubric warm-up',496,historical(k),FINAL/'comparison.json'))
    p=NATIVE/'score_496/paired_scores.csv'
    trained.append(score_row('Native AllTracker','Kubric warm-up',496,get_scores(table(p),'native_',100),p))
    contrasts=[]
    for domain,steps in [('vr',[992,5952,16616,25600]),('kubric',[992,4526,10602,25600])]:
        for step in steps:
            prefix='score_' if domain=='vr' else 'score_kubric_'
            p=NATIVE/(prefix+str(step))/'paired_scores.csv'
            domain_label='VR-Folding' if domain=='vr' else 'Kubric'
            if p.exists():
                both=table(p)
                for label,kind in [('Native AllTracker','native'),('WAN LoRA + AllTracker','wan')]:
                    trained.append(score_row(label,domain_label,step,get_scores(both,kind+'_',100),p))
                for c in C:
                    subset=sorted((r for r in both if r['condition']==c),key=lambda r:(r['category'],r['source_group']))
                    ids=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
                    for m in M:
                        d=np.array([100*(float(r['native_'+m])-float(r['wan_'+m])) for r in subset])
                        lo,hi=np.quantile(d[ids].mean(1),[.025,.975])
                        contrasts.append([f'Native minus WAN, {domain_label}',step,c,m,float(d.mean()),float(lo),float(hi),str(p.relative_to(ROOT))])
            else:
                assert step==25600
                trained.append(score_row('WAN LoRA + AllTracker',domain_label,step,historical(domain),FINAL/'comparison.json'))
                trained.append(['Native AllTracker',domain_label+' – pending final scores',step,*([None]*7),str(p.parent.relative_to(ROOT))])
    sheet('Training milestones',hdr,trained)
    ab=[]
    p=ROOT/'vr_wan_separate_cost_496/after_scores.json'
    fusion=read(p)['summary']
    for key,step in [('before',496),('after',992)]:
        ab.append(score_row('Separate matching costs','VR fusion '+key,step,{c:fusion[c]['scores'][key] for c in C},p))
        for c in C:
            for contrast,data in fusion[c]['paired_pp'].items():
                if key=='after':
                    for m,res in data.items():
                        contrasts.append([contrast,496 if contrast=='initial adapter effect' else 992,c,m,*res,str(p.relative_to(ROOT))])
    aux=[]
    oracle=[]
    for group,step in [('training_evaluation',992),('matching_evaluation',25600),('visibility_evaluation',25600),('visibility_error_oracle',25600)]:
        p=ABL/group/'summary.json'
        data=read(p)
        for arm in dict.fromkeys(r['arm'] for r in data):
            metrics={c:{r['metric']:r['mean'] for r in data if r['appearance']==c and r['arm']==arm} for c in C}
            (oracle if group.endswith('oracle') else ab).append(score_row(arm,group,step,metrics,p))
            for c in C:
                for m in ('false_visible','missed_visible'):
                    aux.append([group,arm,step,c,m,metrics[c][m],str(p.relative_to(ROOT))])
        for r in data:
            contrasts.append([group+' / '+r['arm'],step,r['appearance'],r['metric'],r['difference_pp'],r['low'],r['high'],str(p.relative_to(ROOT))])
    p=REPORT/'calibration/test_scores.csv'
    ab.append(score_row('Threshold 0.85','Fitted on four development assets',25600,get_scores(table(p)),p))
    p=REPORT/'visibility_swap.csv'
    swap=table(p)
    for pos,vis in [('local','local'),('local','open'),('open','local'),('open','open')]:
        scoremap={c:{'AJ':mean(float(r[pos+'_'+vis]) for r in swap if r['condition']==c),'delta_avg':historical('vr' if pos=='local' else 'DiTracker')[c]['delta_avg'],'OA':historical('vr' if vis=='local' else 'DiTracker')[c]['OA']} for c in C}
        oracle.append(score_row(f'{pos} positions + {vis} visibility','Output swap with released DiTracker',25600 if pos=='local' or vis=='local' else None,scoremap,p))
    scoremap={c:{'AJ':mean(float(r['visibility_only_aj']) for r in swap if r['condition']==c),'OA':mean(float(r['visibility_only_oa']) for r in swap if r['condition']==c),'delta_avg':historical('vr')[c]['delta_avg']} for c in C}
    ab.append(score_row('Visibility without confidence','Cutoff 0.60',25600,scoremap,p))
    p=OC/'paired_scores.csv'
    ref={r['clip']:r for r in table(p)}
    jobs=[read(file) for file in (AUDIT/'results/vr_fair100_20261028/queue/alltracker').glob('*.json')]
    for arm in ('control','weighted'):
        rows=[]
        for j in jobs:
            if j['split']!='evaluation':continue
            with np.load(AUDIT/j['path']/'gt.npz') as gt,np.load(OC/arm/(j['clip']+'.npz')) as pred:
                np.testing.assert_array_equal(gt['point_ids'],pred['point_ids'])
                vals=score(gt,pred,pred['queries'],(256,256))
            out={k:100*vals[v] for k,v in zip(M,['average_jaccard','average_pts_within_thresh','occlusion_accuracy'])}
            assert abs(out['AJ']-float(ref[j['clip']][arm+'_AJ']))<1e-7
            rows.append(dict(**out,condition=j['condition'],clip=j['clip']))
        ab.append(score_row('WAN LoRA + AllTracker','Visibility loss weight '+('1' if arm=='control' else '2'),26096,get_scores(rows),p))
    for r in read(OC/'summary.json'):
        for arm in ('parent','control','weighted'):
            aux.append(['Occlusion loss',arm,25600 if arm=='parent' else 26096,r['condition'],r['metric'],r[arm],str((OC/'summary.json').relative_to(ROOT))])
        contrasts.append(['Visibility loss weight 2 minus 1',26096,r['condition'],r['metric'],r['weighted_minus_control_pp'],*r['paired_95_interval_pp'],str((OC/'summary.json').relative_to(ROOT))])
    adaptation=ROOT/'vr_adaptation_496'
    clip_info={j['clip']:j for j in jobs if j['split']=='evaluation'}
    for step,filename,reference in [(25600,'paired.csv','static 0.85'),(26096,'transfer_26096.csv','static 0.60, occlusion-weighted checkpoint'),
                                    (26592,'wan_hard4.csv','static 0.60, 4 px target'),(26592,'wan_five_radii.csv','static 0.60, five-radius target')]:
        hysteresis=adaptation/'wan_hysteresis'/filename
        if not hysteresis.exists():continue
        temporal_rows=table(hysteresis)
        choice=read(hysteresis.parent/'development_selection.json')
        setting=f"Disappearance/reappearance cutoffs {choice['low']:.2f}/{choice['high']:.2f}"
        if step==26592: setting+=' / '+reference.split(', ')[1]
        ab.append(score_row('WAN LoRA + AllTracker',setting,step,get_scores(temporal_rows),hysteresis))
        for c in C:
            rows=sorted((r for r in temporal_rows if r['condition']==c),key=lambda r:(r['category'],r['source_group']))
            assert len(rows)==96 and all(rows[i]['category']==rows[i+23]['category'] for i in range(0,96,24))
            indices=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
            for m in M:
                d=np.array([float(r['diff_'+m]) for r in rows])
                lo,hi=np.quantile(d[indices].mean(axis=1),[.025,.975])
                contrasts.append(['Temporal cutoffs minus '+reference,step,c,m,float(d.mean()),float(lo),float(hi),str(hysteresis.relative_to(ROOT))])
    control=adaptation/'temporal_control/summary.json'
    if control.exists():
        for step,groups in read(control)['results'].items():
            scores={c:{'AJ':groups[c]['methods']['trailing_mean']['AJ_percent']} for c in C}
            ab.append(score_row('WAN LoRA + AllTracker','Causal three-frame mean, cutoff 0.85',int(step),scores,control))
            for c in ('both',*C):
                for metric,estimate in groups[c]['hysteresis_minus']['trailing_mean'].items():
                    contrasts.append(['Two cutoffs minus causal three-frame mean',int(step),c,metric,
                                      estimate['change_pp'],*estimate['ci95_pp'],str(control.relative_to(ROOT))])
    aj={'wan_parent':{k:float(v['weighted_AJ']) for k,v in ref.items()},
        'dit_released':{r['clip']:100*float(r['DiTracker_AJ']) for r in table(ROOT/'vr_ditracker_open/paired_scores.csv')}}
    stages=[
        ('wan_hard4','after','WAN LoRA + AllTracker','4 px confidence target',26592),
        ('wan_five_radii','after','WAN LoRA + AllTracker','Five-radius confidence target',26592),
        ('dit_fresh','before','DiTracker (CogVideoX-2B)','New tracking head and LoRA, before VR',0),
        ('dit_fresh','after','DiTracker (CogVideoX-2B)','New tracking head and LoRA, one VR pass',496),
        ('dit_open','after','DiTracker (CogVideoX-2B)','Released tracking checkpoint, one VR pass',496)]
    for arm,stage,model,label,step in stages:
        p=adaptation/arm/stage/'summary.json'
        if not p.exists():continue
        values=[read(f) for f in p.parent.glob('*.metrics')]
        assert {v['clip'] for v in values}==clip_info.keys() and len(values)==192
        assert len({v['sha256'] for v in values})==1
        for v in values:
            assert v['garment']==clip_info[v['clip']]['source_group']
            v['condition']=clip_info[v['clip']]['condition']
        scores=get_scores(values)
        for c in C:
            for m in M: assert abs(scores[c][m]-read(p)[c][m])<1e-7
        ab.append(score_row(model,label,step,scores,p))
        aj[arm+'_'+stage]={v['clip']:v['AJ'] for v in values}
    for a,b in [('wan_five_radii_after','wan_hard4_after'),('wan_hard4_after','wan_parent'),
                ('wan_five_radii_after','wan_parent'),('dit_open_after','dit_released'),
                ('dit_fresh_after','dit_fresh_before'),('dit_open_after','dit_fresh_after')]:
        if a not in aj or b not in aj:continue
        arm,stage=a.rsplit('_',1)
        for c in C:
            clips=sorted((k for k,j in clip_info.items() if j['condition']==c),key=lambda k:(clip_info[k]['category'],clip_info[k]['source_group']))
            assert len({clip_info[k]['category'] for k in clips})==4 and all(clip_info[clips[i]]['category']==clip_info[clips[i+23]]['category'] for i in range(0,96,24))
            d=np.array([aj[a][k]-aj[b][k] for k in clips])
            indices=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
            lo,hi=np.quantile(d[indices].mean(axis=1),[.025,.975])
            contrasts.append([a+' minus '+b,26592 if arm.startswith('wan') else 496,c,'AJ',float(d.mean()),float(lo),float(hi),str((adaptation/arm/stage/'summary.json').relative_to(ROOT))])
    p=ABL/'occlusion_ranking/paired.csv'
    rank=table(p)
    for c in C:
        for arm in ('control','weighted'):
            for m in ('AUROC','AP'):
                aux.append(['Occlusion ranking',arm,26096,c,m,mean(float(r[arm+'_'+m]) for r in rank if r['condition']==c),str(p.relative_to(ROOT))])
    for name in ('domain_interaction_992','domain_interaction_25600'):
        p=ABL/name/'summary.md'
        if p.exists():
            for line in p.read_text().splitlines():
                fields=[x.strip() for x in line.strip('|').split('|')]
                if fields[0] in C:
                    c,m,wan,native,d=fields
                    estimate,ci=d.split(' [')
                    low,high=ci.rstrip(']').split(', ')
                    contrasts.append(['(VR−Kubric) WAN minus (VR−Kubric) native',int(name.split('_')[-1]),c,m,float(estimate),float(low),float(high),str(p.relative_to(ROOT))])
    p=REPORT/'visibility_swap.csv'
    for c in C:
        subset=[r for r in swap if r['condition']==c]
        for event in ('visible_missed','hidden_reported_visible','reappearance_missed'):
            for arm in ('open','local'):
                fracs=[float(r[arm+'_'+event])/float(r[event+'_count']) for r in subset if float(r[event+'_count'])>0]
                aux.append(['Error conditional on true visibility',arm,25600 if arm=='local' else None,c,event,100*mean(fracs),str(p.relative_to(ROOT))])
    for p,name,step in [(REPORT/'calibration/summary.md','Calibrated minus fixed threshold',25600),
                         (REPORT/'released_alltracker_matched/summary.md','AllTracker 256/3 minus 512/4',None),
                         (ABL/'occlusion_ranking/summary.md','Weight 2 minus 1, ranking',26096)]:
        for line in p.read_text().splitlines():
            fields=[x.strip() for x in line.strip('|').split('|')]
            if fields[0] in C:
                estimate,ci=fields[-1].split(' [')
                low,high=ci.rstrip(']').split(', ')
                contrasts.append([name,step,*fields[:2],float(estimate),float(low),float(high),str(p.relative_to(ROOT))])
    sheet('Ablations',hdr,ab)
    sheet('Oracle and output swaps',hdr,oracle)
    sheet('Visibility detail',['Study','Arm','Step','Appearance','Metric','Score (%)','Source under results/'],aux)
    for directory in ('score_992','score_kubric_4526_vr_5952','score_kubric_10602_vr_16616','score_25600'):
        p=DOMAIN/directory/'comparison.json'
        study=read(p)
        counts=study.get('steps') or dict(vr=study['step'],kubric=study['step'])
        step_label=(counts['vr'] if counts['vr']==counts['kubric'] else f"VR {counts['vr']} / Kubric {counts['kubric']}")
        for c in C:
            for comp,vals in study['summary'][c]['paired_difference_and_ci95_pp'].items():
                for m,ci in vals.items():
                    contrasts.append([f'WAN {comp}',step_label,c,m,*ci,str(p.relative_to(ROOT))])
    p=REPORT/'visibility_swap.csv'
    for key,name in [('local_local','Local textured minus uniform'),('open_open','DiTracker textured minus uniform')]:
        by_app={c:sorted((r for r in swap if r['condition']==c),key=lambda r:(r['category'],r['source_group'])) for c in C}
        assert [r['source_group'] for r in by_app['uniform']]==[r['source_group'] for r in by_app['texture']]
        d=np.array([float(t[key])-float(u[key]) for t,u in zip(by_app['texture'],by_app['uniform'])])
        ids=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        lo,hi=np.quantile(d[ids].mean(1),[.025,.975])
        contrasts.append([name,25600 if key=='local_local' else None,'texture vs uniform','AJ',float(d.mean()),float(lo),float(hi),str(p.relative_to(ROOT))])
    reserve=adaptation/'unused_garments'
    fresh_rows=[]
    for filename,reference,design in [('summary.json','Static 0.85','Frozen primary'),('challenger_summary.json','Three-frame mean 0.85','Secondary')]:
        path=reserve/filename
        if path.exists():
            for appearance,values in read(path)['scores'].items():
                base=values['static'] if 'static' in values else values['trailing_mean']
                fresh_rows.append([design,26096,appearance,'Two thresholds minus '+reference,base,
                                   values['temporal'],values['difference'],*values['paired_interval'],str(path.relative_to(ROOT))])
    path=adaptation/'confidence_interaction.json'
    if path.exists():
        factorial=read(path)
        for key,label,baseline,model in [('five_minus_hard_static','Five minus four, static 0.60','hard_static','five_static'),
                ('five_minus_hard_temporal','Five minus four, temporal 0.60/0.95','hard_temporal','five_temporal'),
                ('interaction','Training target by inference rule','five_minus_hard_static','five_minus_hard_temporal')]:
            original=factorial['contrasts'][key]
            contrasts.append([label,26592,'both','AJ',original['mean'],*original['ci95'],str(path.relative_to(ROOT))])
            repeat=factorial['reserve_contrasts']
            estimate=repeat[key]
            fresh_rows.append(['Secondary',26592,'both',label,repeat[baseline]['mean'],repeat[model]['mean'],
                               estimate['mean'],*estimate['ci95'],str(path.relative_to(ROOT))])
    sheet('24 reserve garments',['Design','Step','Appearance','Paired contrast','Reference','Candidate','AJ change (pp)','95% lower','95% upper','Source under results/'],fresh_rows)
    sheet('Paired differences',['Contrast','Step','Appearance','Metric','Difference (pp)','95% lower','95% upper','Source under results/'],contrasts)
    p=ROOT/'wan_alltracker_epoch_16f/comparison.json'
    data=read(p)
    small=[]
    for arm,v in data['modes'].items():
        for step,key in [(0,'initial'),(496,'after_epoch')]:
            small.append([arm,16,step,v[key]['epe'],100*v[key]['pck4'],str(p.relative_to(ROOT))])
    small.append(['Stationary',16,None,data['stationary']['epe'],100*data['stationary']['pck4'],str(p.relative_to(ROOT))])
    for arm in ('frozen','lora'):
        p=ROOT/'wan_alltracker_pilot'/arm/'metrics.jsonl'
        for line in p.read_text().splitlines():
            v=json.loads(line)
            if 'validation' in v:
                small.append([arm,4,v['step'],mean(a['epe'] for a in v['validation']),100*mean(a['pck4'] for a in v['validation']),str(p.relative_to(ROOT))])
    sheet('Kubric validation',['Model','Frames','Step','EPE (px) ↓','PCK@4 (%) ↑','Source under results/'],small)
    sheet('Protocol',['Item','Definition'],[
        ['Snapshot',datetime.now().strftime('%Y-%m-%d %H:%M EST')],
        ['VR-Folding','96 held-out garments × 2 appearances, 192 clips. Uniform and textured are paired renders.'],
        ['Metrics','AJ = average Jaccard. δ avg = visible-point position accuracy averaged over distance thresholds. OA = occlusion accuracy. All three are percentages, higher is better.'],
        ['Mean AJ','Equal-weight mean across both appearances, using unrounded scores.'],
        ['Training','All continuation step counts include 496 Kubric warm-up updates. Native uses a ConvNeXt backbone with full-network training. The local WAN reconstruction trains an AllTracker head and uses LoRA.'],
        ['Comparability','Match domain and cumulative step before comparing training recipes. Published systems use their benchmark inference settings unless explicitly matched.'],
        ['Ablations','Matching masks remove target matching channels only. The LoRA freeze/update comparison replays 496 identical VR examples.'],
        ['One-pass VR adaptation','496 updates, one 16-frame 256×256 crop per training clip, at most 16 queries, batch 1. WAN resumes from the weight-2 visibility trial. DiTracker uses CogVideoX-2B. Its step count is additional VR updates.'],
        ['Oracle and swaps','Oracle rows use held-out ground truth. Mixed coordinate/visibility rows combine two models for diagnosis.'],
        ['Uncertainty','Paired intervals resample garments within category (2,000 replicates). Training comparisons are conditional on one seed.'],
        ['Validation','Kubric validation uses four reserved sequences. EPE/PCK are distinct from VR-Folding test scores.'],
        ['Blank cells','Unscored run or inapplicable training step.'],
        ['Source root',str(ROOT)]])
    for c in wb['Protocol']['B']:
        c.alignment=Alignment(wrap_text=True,vertical='center')
        wb['Protocol'].row_dimensions[c.row].height=35
    master_header=['Study']+hdr
    master=[[study]+row for study,data in [('Public / stationary',pub),('Training milestones',trained),('Ablations',ab),('Diagnostic or oracle',oracle)] for row in data]
    sheet('All VR-Folding',master_header,master)
    wb.move_sheet(wb['All VR-Folding'],offset=-(len(wb.worksheets)-1))
    wb.active=0
    csv_path=OUT.with_suffix('.csv')
    csv_tmp=csv_path.with_suffix('.csv.tmp')
    with csv_tmp.open('w',newline='',encoding='utf-8-sig') as f:
        writer=csv.writer(f)
        writer.writerow(master_header)
        writer.writerows(master)
    tmp=OUT.with_name(OUT.stem+'.tmp.xlsx')
    wb.save(tmp)
    with_check=load_workbook(tmp,read_only=True)
    assert len(with_check.worksheets)==10 and len(trained)==19 and len(pub)==9
    with_check.close()
    tmp.replace(OUT)
    csv_tmp.replace(csv_path)
    print(OUT, len(trained),'milestone rows',len(ab),'ablation rows',len(oracle),'diagnostic rows')

if __name__=='__main__':
    main()
