"""Render sparse human reference and predictions without interpolating human labels."""
import argparse, csv, html, json, subprocess, sys
from pathlib import Path
import cv2, imageio.v2 as imageio, numpy as np
from PIL import Image
from tracking_benchmark.evaluation.metrics import evaluate

def main():
    p = argparse.ArgumentParser()
    p.add_argument('--reference', required=True)
    p.add_argument('--run', required=True)
    p.add_argument('--clip', required=True)
    p.add_argument('--mode-label', help='Explicit input/temporal condition for the overlay footer; does not alter predictions or scores.')
    a = p.parse_args()
    run = Path(a.run)
    # Apply the same query/protocol/annotation checks as the score command first.
    subprocess.run([sys.executable, '-m', 'tracking_benchmark.evaluation.score_reference',
                    '--reference', a.reference, '--run', a.run,
                    '--output', str(run/'reference_metrics.json')], check=True)
    meta = json.loads((run/'run.json').read_text())
    source = json.loads((Path(a.clip)/'metadata.json').read_text())
    assert source['protocol_id'] == meta['input_metadata']['protocol_id']
    rgb = np.load(Path(a.clip)/'rgb.npy', mmap_mode='r')
    pred = np.load(run/'predictions.npz')
    tracks, pv, queries = pred['tracks'], pred['visible'], pred['queries']
    T, N, _ = tracks.shape
    assert len(rgb) >= T
    ids = list(map(str, pred['point_ids']))
    w, h = meta['input_wh']
    assert rgb.shape[1:3] == (h, w)
    with open(a.reference) as f:
        rows = list(csv.DictReader(f))
    lookup = {(int(r['frame_id']), r['point_id']): r for r in rows}
    gt = np.full_like(tracks, np.nan, dtype=float)
    gv = np.zeros((T, N), bool); pl = gv.copy(); vl = gv.copy()
    details = []
    for r in rows:
        t, j = int(r['frame_id']), ids.index(r['point_id'])
        included = r['role'] == 'object' and r['state'] != 'ambiguous'
        gv[t,j] = r['state'] == 'visible'
        pl[t,j] = included and r['position_labeled'].lower() == 'true'
        vl[t,j] = included and r['visibility_labeled'].lower() == 'true'
        if pl[t,j]: gt[t,j] = [float(r['x']), float(r['y'])]
        scored = pl[t,j] and vl[t,j] and t > queries[j,0]
        finite = np.isfinite(tracks[t,j]).all()
        delta = tracks[t,j] - gt[t,j]
        details.append(dict(point_id=ids[j], frame_id=t, source_frame_id=r['source_frame_id'],
                            reference_state=r['state'], position_scored=bool(scored),
                            pred_visible=bool(pv[t,j]), pred_x=float(tracks[t,j,0]),
                            pred_y=float(tracks[t,j,1]), reference_x=r['x'], reference_y=r['y'],
                            error_working_px=float(np.linalg.norm(delta)) if scored and finite else '',
                            error_256=float(np.linalg.norm(delta*[256/w,256/h])) if scored and finite else '',
                            prediction_finite=bool(finite)))
    with (run/'reference_errors.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=list(details[0]));writer.writeheader();writer.writerows(details)
    per_point = {pid:evaluate(gt[:,j:j+1],gv[:,j:j+1],tracks[:,j:j+1],pv[:,j:j+1],
                  queries[j:j+1,0],w,h,pl[:,j:j+1],vl[:,j:j+1]) for j,pid in enumerate(ids)}
    (run/'per_point_metrics.json').write_text(json.dumps(per_point,indent=2))
    def render(t,review_mode=False):
        im=np.array(rgb[t])
        for j,pid in enumerate(ids):
            if t < queries[j,0]: continue
            xy=tracks[t,j]; r=lookup.get((t,pid))
            if np.isfinite(xy).all():
                pt=tuple(np.rint(xy).astype(int)); color=(255,70,240) if pv[t,j] else (180,180,180)
                cv2.drawMarker(im,pt,color,cv2.MARKER_CROSS if pv[t,j] else cv2.MARKER_TILTED_CROSS,11,2)
                cv2.putText(im,pid+' P',(pt[0]+6,pt[1]+13),cv2.FONT_HERSHEY_SIMPLEX,.4,color,1)
            ref = None
            if t == queries[j,0]: ref=queries[j,1:]
            elif r and r['state']=='visible' and r['position_labeled'].lower()=='true': ref=[float(r['x']),float(r['y'])]
            if ref is not None:
                rp=tuple(np.rint(ref).astype(int));cv2.circle(im,rp,7,(20,255,100),2)
                cv2.putText(im,pid+' R',(rp[0]+7,rp[1]-7),cv2.FONT_HERSHEY_SIMPLEX,.4,(20,255,100),1)
                if np.isfinite(xy).all(): cv2.line(im,rp,pt,(255,190,30),1)
        bar=np.zeros((100,w,3),np.uint8)
        mode=a.mode_label or meta.get('tracking_mode','offline')
        text=[f'{meta.get("model","tracker")} [{mode}] | Frame {t}/{T-1}'+(' | LABELED REVIEW 2 fps' if review_mode else ''),
              'Green ring: human/query | pink +: predicted visible | gray x: hidden',
              ' | '.join(f'{pid}: '+('query' if t==queries[j,0] else lookup.get((t,pid),{}).get('state','unlabeled')) for j,pid in enumerate(ids)),
              'No human positions interpolated. Error lines also show hidden predictions.']
        for k,line in enumerate(text):cv2.putText(bar,line,(6,18+23*k),cv2.FONT_HERSHEY_SIMPLEX,.43,(255,255,255),1)
        return np.concatenate([im,bar])
    with imageio.get_writer(str(run/'reference_overlay.mp4'),fps=source['fps'],codec='libx264',quality=8,macro_block_size=None) as video:
        for t in range(T): video.append_data(render(t))
    samples=sorted(set(int(q[0]) for q in queries)|set(int(r['frame_id']) for r in rows))
    with imageio.get_writer(str(run/'reference_labeled_overlay.mp4'),fps=2,codec='libx264',quality=8,macro_block_size=None) as video:
        for t in samples:video.append_data(render(t,review_mode=True))
    (run/'overlay_manifest.json').write_text(json.dumps(dict(full_video='reference_overlay.mp4',full_frames=T,full_fps=source['fps'],labeled_video='reference_labeled_overlay.mp4',labeled_fps=2,labeled_source_frames=samples,gt_interpolation=False,legend='green ring=human/query; pink cross=predicted visible; gray x=predicted invisible',labeled_timing='inspection slideshow, not original timing'),indent=2))
    selected=[samples[i] for i in np.unique(np.rint(np.linspace(0,len(samples)-1,8)).astype(int))]
    sheet=Image.new('RGB',(w*2,(h+100)*((len(selected)+1)//2)))
    for k,t in enumerate(selected):sheet.paste(Image.fromarray(render(t)),((k%2)*w,(k//2)*(h+100)))
    sheet.save(run/'reference_contact_sheet.jpg',quality=95)
    tr=''.join(f'<tr><td>{pid}</td><td>{m["position_count"]}</td><td>{m["delta_avg"]:.1%}</td><td>{m["average_jaccard"]:.1%}</td><td>{m["pred_visible_recall"]:.1%}</td></tr>' for pid,m in per_point.items() if m['delta_avg'] is not None)
    title=html.escape(meta.get('model','tracker'))
    threshold=meta.get('visibility_threshold','未記錄')
    (run/'review.html').write_text('''<!doctype html><meta charset="utf-8"><title>人工 reference 對照</title>
<style>body{font:18px system-ui;max-width:1100px;margin:35px auto;line-height:1.7}video,img{max-width:100%}td,th{padding:10px;border-bottom:1px solid #ccc}</style>
<h1>人工 reference v0 × '''+title+'''</h1><p>單一標註者、稀疏材料點。綠圈為人工位置（query 影格為初始化）；粉紅十字為模型可見、灰叉為模型不可見。只有人工實際標過的影格才顯示 reference，沒有補插值。影片按來源播放 FPS 輸出。</p>
<video src="reference_overlay.mp4" controls></video><p><a href="reference_overlay.mp4">下載影片</a> · <a href="reference_errors.csv">逐筆誤差 CSV</a> · <a href="reference_metrics.json">總分</a> · <a href="per_point_metrics.json">逐點分數</a></p>
<p>完整影片保留原 FPS，GT 只出現在已標影格。下面是僅標註影格的 2 fps 慢速檢視，每格停留半秒，方便比較 GT 與預測；這不是原始播放時間。</p><video src="reference_labeled_overlay.mp4" controls></video><p><a href="reference_labeled_overlay.mp4">下載 GT＋預測慢速檢視影片</a></p>
<table><tr><th>點</th><th>可見位置筆數</th><th>δ avg</th><th>AJ</th><th>可見召回率</th></tr>'''+tr+'''</table><p>δ 使用縮放至 256×256 座標後的 1/2/4/8/16 像素閾值平均；AJ 同時計入位置與可見性。本次可見性閾值為 '''+str(threshold)+'''。這是固定 queries 的稀疏 2D 評估，不是完整 TraceExtract 重現、3D GT 或下游上限的驗證。</p><p>請在完成其他盲標之前避免參照模型位置；需要複核時另存 reference v1 並記錄理由，保留 v0。</p><img src="reference_contact_sheet.jpg">''')
    print('Comparison artifacts:',run)

if __name__=='__main__': main()
