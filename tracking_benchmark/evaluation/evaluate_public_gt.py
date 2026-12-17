"""GT-only scoring, paired source bootstrap and overlays; never feeds inference."""
from tracking_benchmark import repository_relative_path
import argparse,html,json,sys,hashlib
from pathlib import Path
import cv2,numpy as np,imageio.v2 as imageio
from tracking_benchmark.core.event_diagnostics import ROOT,read_json,write_json,sha
from tracking_benchmark.evaluation.metrics import evaluate
from tracking_benchmark.data.public_gt_controls import events


def official_ajrd(gt,pred,wh):
    # Official metric requires a fully known visibility timeline. Never map unknown to hidden.
    keep=gt["visibility_labeled"].all(0)&np.isfinite(gt["tracks"]).all((0,2))
    if not keep.any():return dict(status="no fully known tracks",point_count=0,values=None)
    import importlib.util,torch
    path=ROOT/"external/tapnet/tapnet/tapnextpp/metrics/aj_rd.py"
    spec=importlib.util.spec_from_file_location("official_ajrd",path);module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    scale=np.array([256/wh[0],256/wh[1]])
    a=torch.tensor(pred["tracks"][:,keep]*scale,dtype=torch.float32)[None]
    b=torch.tensor(gt["tracks"][:,keep]*scale,dtype=torch.float32)[None]
    pv=torch.tensor(pred["visible"][:,keep])[None];gv=torch.tensor(gt["visible"][:,keep])[None]
    result=module.compute_redetection_metrics(a,pv,b,gv)
    raw=module.compute_raw_redetection_stats(a,pv,b,gv)
    return dict(status="official function on fully known subset; exported-frame units",point_count=int(keep.sum()),eligible_record_events=0 if raw is None else len(raw["durations"]),values={k:(float(v) if np.isfinite(v) else None) for k,v in result.items() if not k.startswith("raw_stats/")},source_sha256=sha(path))


def recovery_stats(errors,pred_visible,gt_visible,known,anchor):
    end=anchor
    while end<len(errors) and gt_visible[end] and known[end]:end+=1
    good=(np.asarray(errors)[anchor:end]<4)&np.asarray(pred_visible)[anchor:end]
    success=np.flatnonzero(good)
    if not len(success):return dict(delay_exported_frames=None,consecutive_correct_visible_frames=0,censored_at_gt_visibility_boundary=False,visible_streak_frames=len(good))
    offset=int(success[0]);alive=0
    for ok in good[offset:]:
        if not ok:break
        alive+=1
    return dict(delay_exported_frames=offset,consecutive_correct_visible_frames=alive,censored_at_gt_visibility_boundary=offset+alive==len(good),visible_streak_frames=len(good))

def score(clip,folder,include_ajrd=True):
    meta=read_json(clip/'metadata.json');gt=np.load(clip/'gt.npz');pred=np.load(folder/'predictions.npz');q=pred['queries'];qs=read_json(clip/'queries.json')
    assert pred['tracks'].shape==gt['tracks'].shape and list(map(str,pred['point_ids']))==list(map(str,gt['point_ids']))
    np.testing.assert_allclose(q,np.array([[x['frame_id'],x['x'],x['y']] for x in qs]),atol=1e-4,rtol=0)
    W,H=meta['working_wh'];m=evaluate(gt['tracks'],gt['visible'],pred['tracks'],pred['visible'],q[:,0],W,H,gt['position_labeled'],gt['visibility_labeled'])
    init_errors=np.linalg.norm((q[:,1:]-gt['tracks'][q[:,0].astype(int),np.arange(len(q))])*[256/W,256/H],axis=-1)
    err=np.linalg.norm((pred['tracks']-gt['tracks'])*[256/W,256/H],axis=-1);finite=np.isfinite(pred['tracks']).all(-1);err[~finite]=np.inf
    valid=(np.arange(len(err))[:,None]>q[:,0])&gt['visible']&gt['visibility_labeled']&gt['position_labeled']
    initial_pred_errors=np.linalg.norm((pred['tracks'][q[:,0].astype(int),np.arange(len(q))]-gt['tracks'][q[:,0].astype(int),np.arange(len(q))])*[256/W,256/H],axis=-1)
    m.update(initial_prediction_error256=initial_pred_errors.tolist(),initial_query_error256=init_errors.tolist(),correct_visible4=float(((err<4)&pred['visible'])[valid].mean()) if valid.any() else None,visibility_reference=meta['visibility_kind'])
    hold=np.repeat(q[None,:,1:],len(err),axis=0);m['stationary_pck4']=evaluate(gt['tracks'],gt['visible'],hold,np.ones_like(gt['visible']),q[:,0],W,H,gt['position_labeled'],gt['visibility_labeled'])['pck']['4']
    initial=gt['tracks'][q[:,0].astype(int),np.arange(len(q))];displacement=np.linalg.norm((gt['tracks']-initial)*[256/W,256/H],axis=-1);moving=valid&(displacement>=16)
    m['large_displacement_count']=int(moving.sum());m['large_displacement_pck4']=float((err<4)[moving].mean()) if moving.any() else None
    event_rows=[]
    for j in range(len(q)):
        for anchor in events(gt['visible'][:,j],gt['visibility_labeled'][:,j]):
            if anchor<=q[j,0]:continue
            row=dict(point_id=str(pred['point_ids'][j]),anchor=anchor,source_frame=meta['source_frame_ids'][anchor])
            for h in (5,15,30):
                if anchor+h<=len(err):
                    mask=valid[anchor:anchor+h,j];row[str(h)]=dict(visible_count=int(mask.sum()),pck4=float((err[anchor:anchor+h,j][mask]<4).mean()) if mask.any() else None,correct_visible4=float(((err[anchor:anchor+h,j]<4)&pred['visible'][anchor:anchor+h,j])[mask].mean()) if mask.any() else None)
            row['recovery']=recovery_stats(err[:,j],pred['visible'][:,j],gt['visible'][:,j],gt['visibility_labeled'][:,j],anchor)
            event_rows.append(row)
    if include_ajrd and np.all(q[:,0]==0):m['AJ_RD']=official_ajrd(gt,pred,[W,H])
    return m,event_rows

def render(clip,folder,output):
    output.mkdir(parents=True,exist_ok=True);meta=read_json(clip/'metadata.json');rgb=np.load(clip/'rgb.npy',mmap_mode='r');gt=np.load(clip/'gt.npz');p=np.load(folder/'predictions.npz');H,W=rgb.shape[1:3];snap=[]
    video=output/'overlay.mp4'
    if not video.exists():
        with imageio.get_writer(str(video),fps=15,codec='libx264',quality=7,macro_block_size=None,ffmpeg_params=['-threads','2']) as writer:
            for t,frame in enumerate(rgb):
                im=np.array(frame);cv2.rectangle(im,(0,0),(W,27),(0,0,0),-1);cv2.putText(im,f'{t} / source {meta["source_frame_ids"][t]} | GT green; pred magenta (hollow=hidden)',(3,17),0,.32,(255,255,255),1)
                for j,pid in enumerate(p['point_ids']):
                    if t<p['queries'][j,0]:continue
                    ref=gt['tracks'][t,j];xy=p['tracks'][t,j];known=gt['visibility_labeled'][t,j]
                    if np.isfinite(ref).all() and known and gt['visible'][t,j]:
                        pt=tuple(np.rint(ref).astype(int));cv2.circle(im,pt,5,(0,255,0),1);cv2.putText(im,str(pid),pt,0,.3,(255,255,255),1)
                    elif np.isfinite(ref).all() and not known:cv2.drawMarker(im,tuple(np.rint(ref).astype(int)),(255,210,0),markerType=cv2.MARKER_TILTED_CROSS,markerSize=5,thickness=1)
                    if np.isfinite(xy).all():
                        pt=tuple(np.rint(xy).astype(int));cv2.circle(im,pt,3,(255,0,255),-1 if p['visible'][t,j] else 1)
                        if known and gt['visible'][t,j] and np.isfinite(ref).all():cv2.line(im,pt,tuple(np.rint(ref).astype(int)),(255,120,0),1)
                # Codec accepts even frame dimensions without shifting GT coordinates.
                im=cv2.copyMakeBorder(im,0,H%2,0,W%2,cv2.BORDER_CONSTANT,value=(0,0,0));writer.append_data(im)
                if t in (0,len(rgb)//3,len(rgb)*2//3,len(rgb)-1):snap.append(im)
        if snap:cv2.imwrite(str(output/'contact_sheet.jpg'),cv2.cvtColor(np.concatenate(snap,axis=1),cv2.COLOR_RGB2BGR))
    return video

def bootstrap(values,seed=0,n=2000,family=None):
    x=np.array(values,float)
    if not len(x):return None
    if len(x)==1:return dict(mean=float(x[0]),ci95=None,groups=1,scope='one independent source; uncertainty not estimable',seed=seed,resamples=0,family_size=family,familywise_ci=None)
    rng=np.random.default_rng(seed);means=x[rng.integers(0,len(x),(n,len(x)))].mean(1)
    result=dict(mean=float(x.mean()),ci95=np.quantile(means,[.025,.975]).tolist(),groups=len(x),scope='paired group bootstrap when differences supplied; small samples exploratory',seed=seed,resamples=n)
    if family is not None:result.update(family_size=family,familywise_confidence=1-.05/family,familywise_ci=np.quantile(means,[.025/family,1-.025/family]).tolist())
    return result

def report(campaign_paths,output,overlays=False):
    output.mkdir(parents=True,exist_ok=True);rows=[]
    for campaign_path in campaign_paths:
        camp=read_json(campaign_path);plan=read_json(camp['plan']);specs={Path(x['path']).name:x for x in plan['clips']}
        for job in camp['jobs']:
            if job['status'] not in ('completed','cached'):continue
            folder=ROOT/job.get('output',str(Path(campaign_path).parent/ job['clip']/job['model']));clip=ROOT/specs[job['clip']]['path']
            if not (folder/'run.json').exists():continue
            m,ev=score(clip,folder);meta=read_json(clip/'metadata.json');r=dict(clip=clip.name,source_group=meta['source_group'],dataset=meta['dataset'],split=specs[job['clip']]['split'],model=job['model'],control=meta.get('control_kind','exact_frame0_GT'),metrics=m,events=ev,run=str(repository_relative_path(folder, ROOT)),predictions_sha256=sha(folder/'predictions.npz'),gt_sha256=sha(clip/'gt.npz'),metadata_sha256=sha(clip/'metadata.json'),process_end_to_end_seconds=job.get('process_end_to_end_seconds'),run_provenance=read_json(folder/'run.json'))
            if overlays:
                video=render(clip,folder,output/'overlays'/Path(campaign_path).parent.name/clip.name/job['model']);r['overlay']=str(video.relative_to(output))
            rows.append(r)
    summary=[]
    for dataset in sorted({x['dataset'] for x in rows}):
        for model in sorted({x['model'] for x in rows}):
            xs=[x for x in rows if x['dataset']==dataset and x['model']==model and x['control']=='exact_frame0_GT' and x['split']=='heldout']
            if not xs:continue
            summary.append(dict(dataset=dataset,model=model,pck4=bootstrap([x['metrics']['pck']['4'] for x in xs]),correct_visible4=bootstrap([x['metrics']['correct_visible4'] for x in xs]),large_displacement_pck4=bootstrap([x['metrics']['large_displacement_pck4'] for x in xs if x['metrics']['large_displacement_pck4'] is not None]),AJ_RD=bootstrap([x['metrics']['AJ_RD']['values']['AJ_RD'] for x in xs if x['metrics'].get('AJ_RD',{}).get('values') is not None and x['metrics']['AJ_RD']['values']['AJ_RD'] is not None])))
    contrasts=[]
    for dataset in sorted({x['dataset'] for x in rows}):
        for model in sorted({x['model'] for x in rows}):
            exact={x['source_group']:x for x in rows if x['dataset']==dataset and x['model']==model and x['control']=='exact_frame0_GT' and x['split']=='heldout'}
            pert={x['source_group']:x for x in rows if x['dataset']==dataset and x['model']==model and x['control'].startswith('query x-offset') and x['split']=='heldout'}
            gs=sorted(set(exact)&set(pert))
            if gs:contrasts.append(dict(dataset=dataset,model=model,comparison='exact minus perturbed PCK4',effect=bootstrap([exact[g]['metrics']['pck']['4']-pert[g]['metrics']['pck']['4'] for g in gs],n=10000,family=12),group_ids=gs))
    write_json(output/'report.json',dict(scorer_sha256=sha(__file__),scope='custom frame0 GT queries; DOT visibility proxy; VR new render; scene/trial macro not frames as independent',rows=rows,summary=summary,paired_initialization=contrasts,source_campaign_hashes={str(x):sha(x) for x in campaign_paths}))
    make_html(output,rows,summary,contrasts)
    print('SCORED',len(rows),'summaries',len(summary),flush=True)

def make_html(output,rows,summary,contrasts):
    payload=json.dumps([dict(clip=r['clip'],dataset=r['dataset'],model=r['model'],control=r['control'],split=r['split'],pck4=r['metrics']['pck']['4'],correct_visible=r['metrics']['correct_visible4'],init=r['metrics']['initial_query_error256'],overlay=r.get('overlay'),events=r['events'],run=r['run'],prediction_hash=r['predictions_sha256']) for r in rows],ensure_ascii=False).replace('</','<\\/')
    document='''<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>Public GT Tracking Review</title><style>body{font:16px system-ui;background:#141922;color:#eee;margin:24px}select,button,input,textarea{font:inherit;margin:6px;padding:8px}video{max-width:100%;max-height:65vh}pre{white-space:pre-wrap}textarea{width:90%;height:80px}.hint{color:#bdd0e9}</style><h1>Public GT Tracking Review</h1><p class="hint">GT綠圈；prediction紫色，空心代表模型判hidden；黃叉GT不確定。播放15fps僅視覺化。DOT為重建mesh與self-visibility proxy；VR為新固定相機cloth-only render。這些是custom frame0 queries，非官方全benchmark。</p><select id="choose"></select><br><video id="player" controls></video><pre id="detail"></pre><label>影片影格 <input id="frame" type="number" min="0"></label><label>點ID <input id="point"></label><br><select id="tag"><option>background_lock</option><option>wrong_material_or_layer</option><option>false_hidden</option><option>false_visible</option><option>initialization_alignment</option><option>GT_or_visibility_uncertain</option><option>successful_recovery</option><option>other</option></select><br><textarea id="note" placeholder="你的肉眼觀察／理由；不會更改GT"></textarea><br><button id="save">儲存此筆觀察</button><button id="export">匯出 review JSON</button><pre id="saved"></pre><script>const rows=PAYLOAD;const key='public_gt_review_v1';let notes=JSON.parse(localStorage.getItem(key)||'[]');const q=document.querySelector.bind(document);rows.forEach((r,i)=>{let o=document.createElement('option');o.value=i;o.textContent=`${r.dataset} / ${r.clip} / ${r.model} / ${r.control}`;q('#choose').append(o)});function show(){const r=rows[+q('#choose').value];q('#player').src=r.overlay||'';q('#detail').textContent=JSON.stringify(r,null,2);q('#saved').textContent=notes.length+'筆質性觀察';}q('#choose').onchange=show;q('#save').onclick=()=>{let r=rows[+q('#choose').value];notes.push({clip:r.clip,model:r.model,control:r.control,prediction_hash:r.prediction_hash,frame_id:+q('#frame').value,point_id:q('#point').value,tag:q('#tag').value,note:q('#note').value});localStorage.setItem(key,JSON.stringify(notes));show()};q('#export').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify({schema:'public-gt-qualitative-review-v1',scope:'human observations; not GT edits',notes},null,2)],{type:'application/json'}));a.download='public_gt_qualitative_review.json';a.click()};show();</script></html>'''.replace('PAYLOAD',payload)
    (output/'review.html').write_text(document)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--campaigns',type=Path,nargs='+',required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--overlays',action='store_true');a=p.parse_args();report(a.campaigns,a.output,a.overlays)
