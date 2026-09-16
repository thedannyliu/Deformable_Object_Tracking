"""Build a local video-first catalog of scored human-reference runs."""
import html,json
from collections import defaultdict
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    dest=ROOT/'results';groups=defaultdict(list)
    for path in sorted(dest.glob('*/reference_metrics.json')):
        run=path.parent
        if not (run/'run.json').exists() or not (run/'reference_overlay.mp4').exists():continue
        meta=json.loads((run/'run.json').read_text());metrics=json.loads(path.read_text())
        label=meta['model']+' / '+meta.get('tracking_mode','offline')
        groups[meta['input_metadata']['clip_id']].append((run,meta,metrics,label))
    style='<style>body{font:18px system-ui;max-width:1100px;margin:35px auto;line-height:1.8}video{width:100%;max-width:960px}article{border-top:2px solid #ddd;margin-top:30px;padding-top:20px}td,th{padding:10px;border-bottom:1px solid #ddd}a{color:#086780}</style>'
    intro='<p><a href="audit_6clips.html">六片總覽與 PPT</a> · <a href="dino_audit.html">DINOv2 選點實驗</a> · <a href="common_metrics.html">各模型共同 metrics 與分組等權比較表</a></p><p>GT 為單人獨立人工 reference v0；未標影格不插值。綠圈＝GT／query；粉紅十字＝模型可見；灰叉＝模型不可見。模型不可見時仍顯示預測位置，方便檢查失敗。</p>'
    index=['<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>GT + prediction overlays</title>'+style+'<h1>GT＋模型預測影片</h1>'+intro+'<ul>']
    for clip,runs in sorted(groups.items()):
        name=clip+'_results.html';index.append(f'<li><a href="{name}">{html.escape(clip)}</a>：{len(runs)} 個已評分結果</li>')
        body=['<!doctype html><html lang="zh-Hant"><meta charset="utf-8"><title>'+html.escape(clip)+' overlays</title>'+style+'<h1>'+html.escape(clip)+'：GT＋模型預測</h1><a href="index.html">所有影片</a>'+intro]
        body.append('<table><tr><th>模型</th><th>δ avg ↑</th><th>AJ ↑</th><th>可見召回率 ↑</th></tr>')
        for run,meta,m,label in runs:
            body.append(f'<tr><td><a href="#{run.name}">{html.escape(label)}</a></td><td>{m["delta_avg"]:.2%}</td><td>{m["average_jaccard"]:.2%}</td><td>{m["pred_visible_recall"]:.2%}</td></tr>')
        body.append('</table><p>δ avg 是 1/2/4/8/16 px@256 的平均 PCK。這是固定人工 queries 的 2D 投影評估；DINO support 評分相同人工 probes，其餘自動點另作診斷，非完整官方 TraceExtract 重現。</p>')
        for run,meta,m,label in runs:
            rel=run.name;body.append(f'<article id="{rel}"><h2>{html.escape(label)}</h2><p>{meta["frames_run"]} 幀 · {meta["query_count"]} queries · {m["reference_rows"]} 筆 reference · <a href="{rel}/review.html">逐點結果</a></p>')
            body.append(f'<p>完整來源 MP4 播放速率 GT＋預測 overlay（不代表經驗證的採集時鐘） · <a href="{rel}/reference_overlay.mp4">下載 MP4</a></p><video controls preload="none" src="{rel}/reference_overlay.mp4"></video>')
            if (run/'reference_labeled_overlay.mp4').exists():
                body.append(f'<p>僅標註影格，2 fps 慢速檢視（每格半秒，非原始時間） · <a href="{rel}/reference_labeled_overlay.mp4">下載 MP4</a></p><video controls preload="none" src="{rel}/reference_labeled_overlay.mp4"></video>')
            body.append('</article>')
        body.append('</html>');(dest/name).write_text('\n'.join(body))
    index.append('</ul><p>此頁列出已有人工 reference 且完成評分的結果；未有人工標註的舊 demo 不能產生 GT overlay。</p></html>')
    (dest/'index.html').write_text('\n'.join(index));print('Video catalog:',dest/'index.html')
if __name__=='__main__':main()
