"""Validate paired inputs and aggregate shared, sparse TAP-Vid metrics by video.

Only explicitly registered runs enter this comparison. Missing clips never
silently become a smaller, easier evaluation set.
"""
import argparse,csv,hashlib,html,json
from pathlib import Path
import numpy as np
from metrics import METRIC_PROTOCOL

ROOT=Path(__file__).resolve().parents[1]
SCALARS=['delta_avg','average_jaccard','occlusion_accuracy','pred_visible_recall',
         'false_visible_rate','missing_rate','epe_256_finite','p90_epe_256_finite']

def macro_average(per_clip,expected_clips):
    if set(per_clip)!=set(expected_clips):return None
    out={}
    for key in SCALARS:
        values=[per_clip[c][key] for c in expected_clips]
        out[key]=float(np.mean(values)) if all(v is not None for v in values) else None
    for key in ['pck','jaccard']:
        out[key]={t:float(np.mean([per_clip[c][key][t] for c in expected_clips]))
                  if all(per_clip[c][key][t] is not None for c in expected_clips) else None
                  for t in ['1','2','4','8','16']}
    return out

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def main():
    p=argparse.ArgumentParser();p.add_argument('--manifest',default='results/tracker_comparison_jobs.json');a=p.parse_args()
    manifest=json.loads((ROOT/a.manifest).read_text());assert manifest['metric_protocol']==METRIC_PROTOCOL
    expected={}
    for clip,spec in manifest['clips'].items():
        inp=json.loads((ROOT/spec['prepared']/'metadata.json').read_text())
        qs=json.loads((ROOT/spec['queries']).read_text())
        expected[clip]=(inp,{q['point_id']:[q['frame_id'],q['x'],q['y']] for q in qs},sha(ROOT/spec['reference']))
    methods=[];flat=[];counts={}
    for method in manifest['methods']:
        per_clip={};details={};pending=[]
        for clip in expected:
            spec=method['runs'].get(clip)
            if spec is None:pending.append(clip+': no registered run');continue
            run=ROOT/spec['path'];files=['run.json','predictions.npz','reference_metrics.json','reference_overlay.mp4','reference_labeled_overlay.mp4','overlay_manifest.json']
            if not all((run/f).is_file() for f in files):pending.append(clip+': artifacts incomplete');continue
            meta=json.loads((run/'run.json').read_text());m=json.loads((run/'reference_metrics.json').read_text());overlay=json.loads((run/'overlay_manifest.json').read_text())
            inp,queries,refsha=expected[clip]
            for key in ['clip_id','source_sha256','protocol_id']:
                assert meta['input_metadata'][key]==inp[key],(run,key)
            assert m['metric_protocol']==METRIC_PROTOCOL and m['reference_sha256']==refsha,run
            assert meta['input_wh']==inp['working_wh'] and meta['frames_run']==inp['frames'],run
            assert overlay['full_frames']==inp['frames'] and overlay['gt_interpolation'] is False,run
            with np.load(run/'predictions.npz') as pred:
                ids=list(map(str,pred['point_ids']));assert len(ids)==len(queries) and set(ids)==set(queries),run
                assert pred['tracks'].shape==(inp['frames'],len(queries),2),run
                assert pred['visible'].shape==(inp['frames'],len(queries)),run
                assert np.allclose(pred['queries'],[queries[i] for i in ids],rtol=0,atol=1e-4),run
            this_counts=tuple(m[k] for k in ['position_count','visibility_count','joint_count','reference_rows'])
            assert clip not in counts or counts[clip]==this_counts,(run,'different evaluation masks')
            counts[clip]=this_counts;per_clip[clip]=m
            details[clip]={'run':spec['path'],'job_id':spec['job_id'],'internal_hw':meta['internal_hw'],
                           'visibility_threshold':meta.get('visibility_threshold'),'tracking_mode':meta.get('tracking_mode','offline'),
                           'reference_sha256':refsha,'query_sha256':sha(ROOT/manifest['clips'][clip]['queries'])}
            flat.append({'method':method['id'],'clip':clip,'run':spec['path'],**{k:m[k] for k in SCALARS},
                         **{f'pck_{t}':v for t,v in m['pck'].items()},'position_count':m['position_count'],'visibility_count':m['visibility_count']})
        methods.append({'id':method['id'],'label':method['label'],'per_clip':per_clip,'details':details,
                        'macro':macro_average(per_clip,expected),'pending':pending})
    groups={g:[c for c in expected if c.startswith('rigid_')==is_rigid]
            for g,is_rigid in [('deformable',False),('rigid',True)]}
    for method in methods:
        method['group_macro']={g:macro_average({c:method['per_clip'][c] for c in clips if c in method['per_clip']},clips)
                               if clips else None for g,clips in groups.items()}
    report={'metric_protocol':METRIC_PROTOCOL,'aggregation':'equal-weight mean of per-video scores; complete clip sets only',
            'primary':'delta_avg','secondary':'average_jaccard; native official visibility rules',
            'scope':f'{len(expected)} dev videos, fixed human queries, single-annotator sparse 2D reference; no 3D or downstream ceiling claim',
            'clips':manifest['clips'],'groups':groups,'methods':methods}
    dest=ROOT/'results';(dest/'common_metrics.json').write_text(json.dumps(report,indent=2))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    fig,axes=plt.subplots(1,len(expected)+1,figsize=(5*(len(expected)+1),4.5),sharey=True)
    thresholds=[1,2,4,8,16]
    for method in methods:
        if method['macro'] is None:continue
        for ax,values in zip(axes,[method['per_clip'][c] for c in expected]+[method['macro']]):
            ax.plot(thresholds,[100*values['pck'][str(t)] for t in thresholds],marker='o',label=method['label'])
    for ax,title in zip(axes,list(expected)+['Equal-weight video mean']):
        ax.set_title(title,fontsize=10);ax.set_xscale('log',base=2);ax.set_xticks(thresholds,thresholds)
        ax.set_xlabel('Strict error threshold (px @ 256)');ax.set_ylim(0,100);ax.grid(alpha=.2)
    axes[0].set_ylabel('PCK (%)');axes[-1].legend(fontsize=7);fig.tight_layout()
    fig.savefig(dest/'common_pck.png',dpi=180);plt.close(fig)
    if flat:
        with (dest/'common_metrics.csv').open('w') as f:
            writer=csv.DictWriter(f,fieldnames=list(flat[0]));writer.writeheader();writer.writerows(flat)
    def percent(v):return '—' if v is None else f'{v*100:.2f}%'
    body=['<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>共同 tracking metrics</title>',
          '<style>body{font:17px system-ui;max-width:1200px;margin:30px auto;line-height:1.8}td,th{padding:9px;border-bottom:1px solid #ccc}table{border-collapse:collapse}a{color:#086780}</style>',
          '<h1>相同 GT 的 tracking 比較</h1><p><a href="index.html">GT＋prediction 影片</a> · <a href="common_metrics.csv">每片 CSV</a> · <a href="common_metrics.json">完整 JSON／PCK 曲線資料</a></p>',
          '<p>主指標 δ avg：1/2/4/8/16 px@256 的平均 PCK，所有已標可見 GT 均在分母；模型判不可見仍評位置，缺失位置算失敗。AJ 同時評位置與可見性，使用各模型官方可見性判定。</p>',
          f'<p>每片先計分，再將 {len(expected)} 片等權平均。只有全部指定影片都完成且通過輸入／query／GT hash／影格數檢查的方法才有總分。不同模型內部解析度與未來影格使用不同，這是同 RGB 的完整系統比較。</p>',
          '<table><tr><th>模型</th>'+''.join('<th>'+html.escape(c)+' δ ↑</th>' for c in expected)+'<th>等權 δ ↑</th><th>等權 AJ ↑</th><th>可見召回率 ↑</th><th>誤判可見率 ↓</th><th>缺失率 ↓</th></tr>']
    for method in sorted(methods,key=lambda m:-(m['macro']['delta_avg'] if m['macro'] else -1)):
        row=[html.escape(method['label'])]
        for clip in expected:
            if clip in method['per_clip']:
                rel=Path(method['details'][clip]['run']).name
                row.append(f'<a href="{rel}/review.html">'+percent(method['per_clip'][clip]['delta_avg'])+'</a>')
            else:row.append('未完成')
        row += [percent(method['macro'][k]) if method['macro'] else '—' for k in ['delta_avg','average_jaccard','pred_visible_recall','false_visible_rate','missing_rate']]
        body.append('<tr>'+''.join('<td>'+v+'</td>' for v in row)+'</tr>')
    body.append('</table><h2>Rigid / deformable 等權影片平均</h2><table><tr><th>Method</th><th>Deformable δ / AJ</th><th>Rigid δ / AJ</th></tr>')
    for method in methods:
        vals=[method['group_macro'][g] for g in ['deformable','rigid']]
        body.append('<tr><td>'+html.escape(method['label'])+'</td>'+''.join('<td>'+(' / '.join(percent(v[k]) for k in ['delta_avg','average_jaccard']) if v else '—')+'</td>' for v in vals)+'</tr>')
    body.append('</table><p>EPE／每片 P90 的平均僅作診斷，缺失預測另報。DINO support 僅評分原始人工 probes；自動點没有獨立 GT，另見 <a href="dino_audit.html">DINO 選點與影片</a>。加入自動點會改變 tracker 的點集合與運算，不是純選點效應。</p><img style="width:100%" src="common_pck.png" alt="Per-video and equal-weight PCK curves"><p>此小型 dev 集合不提供一般化排名或統計顯著性。Rigid 與 deformable 場景、紋理、影像中物體尺寸、遮擋及取樣密度未配對，亦不能由 2D 分數證明 μ₀ 下游訓練上限。</p></html>')
    (dest/'common_metrics.html').write_text('\n'.join(body))
    for m in methods:print(m['label'],m['macro']['delta_avg'] if m['macro'] else m['pending'])

if __name__=='__main__':main()
