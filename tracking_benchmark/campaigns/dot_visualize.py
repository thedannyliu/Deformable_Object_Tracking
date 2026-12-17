"""Interactive viewer (default) or static export for one prepared clip + saved predictions.

Default: starts a local web app with a scrubbable GT / prediction view, trails, per-point
toggles, an outcome timeline and live error readout. Use --export for mp4/png/json files.

Builds on evaluation.evaluate_public_gt.render (single-panel overlay): same colour
conventions for GT (rings) and prediction (filled = visible, X = hidden), plus motion
trails and a per-point agreement timeline so occlusion failures are easy to locate.
Reads saved artifacts only; never feeds inference.

    python -m tracking_benchmark.campaigns.dot_visualize \
      --clip results/dot_C01/data \
      --prediction results/dot_C01/inference/data/cotracker3_online          # serve on :8765
    ... --export --output results/dot_C01/visualization                      # files instead
"""
import argparse
import base64
import json
import re
import functools
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import cv2
import imageio
import matplotlib
import numpy as np
matplotlib.use('Agg')
import matplotlib.pyplot as plt

TRAIL = 20
ROW = 14
# timeline states: (GT visible, pred visible) outcomes, RGB
STATES = {'both_visible': (60, 190, 90), 'false_hidden': (225, 60, 60), 'false_visible': (240, 160, 40),
          'both_hidden': (110, 110, 110), 'unlabeled': (35, 35, 55), 'before_query': (0, 0, 0)}


def load(clip, folder):
    gt = np.load(clip / 'gt.npz'); pred = np.load(folder / 'predictions.npz')
    meta = json.loads((clip / 'metadata.json').read_text())
    return np.load(clip / 'rgb.npy', mmap_mode='r'), gt, pred, meta


def states(gt, pred):
    """Per-frame/per-point outcome index into STATES, and pixel error where GT is visible+labeled."""
    T, N = pred['visible'].shape
    names = list(STATES); out = np.full((T, N), names.index('unlabeled'), np.uint8)
    labeled = gt['visibility_labeled'] & gt['position_labeled']
    gv, pv = gt['visible'], pred['visible']
    out[labeled & gv & pv] = names.index('both_visible')
    out[labeled & gv & ~pv] = names.index('false_hidden')
    out[labeled & ~gv & pv] = names.index('false_visible')
    out[labeled & ~gv & ~pv] = names.index('both_hidden')
    for j, q in enumerate(pred['queries'][:, 0].astype(int)):
        out[:q, j] = names.index('before_query')
    err = np.linalg.norm(pred['tracks'] - gt['tracks'], axis=-1)
    err[~(labeled & gv)] = np.nan
    return out, err


def colors(n):
    return [tuple(int(255 * c) for c in plt.get_cmap('tab10')(i % 10)[:3]) for i in range(n)]


def panel(im, t, tracks, vis, ids, queries, cols, kind, gt_vis=None, gt_known=None):
    im = np.ascontiguousarray(im).copy()
    for j, pid in enumerate(ids):
        if t < queries[j]: continue
        lo = max(queries[j], t - TRAIL)
        seg = tracks[lo:t + 1, j]
        for a, b in zip(seg[:-1], seg[1:]):
            if np.isfinite(a).all() and np.isfinite(b).all():
                cv2.line(im, tuple(np.rint(a).astype(int)), tuple(np.rint(b).astype(int)), cols[j], 1, cv2.LINE_AA)
        p = tracks[t, j]
        if not np.isfinite(p).all(): continue
        pt = tuple(np.rint(p).astype(int))
        if kind == 'gt':
            if gt_known[t, j] and gt_vis[t, j]: cv2.circle(im, pt, 6, cols[j], 2, cv2.LINE_AA)
            elif gt_known[t, j]: cv2.circle(im, pt, 6, (150, 150, 150), 1, cv2.LINE_AA)  # known hidden
            else: cv2.drawMarker(im, pt, (255, 210, 0), cv2.MARKER_TILTED_CROSS, 7, 1)  # unknown label
        elif vis[t, j]: cv2.rectangle(im, (pt[0] - 3, pt[1] - 3), (pt[0] + 3, pt[1] + 3), cols[j], -1)
        else: cv2.drawMarker(im, pt, cols[j], cv2.MARKER_TILTED_CROSS, 9, 2)
        cv2.putText(im, str(pid), (pt[0] + 7, pt[1] - 5), 0, .35, (255, 255, 255), 1, cv2.LINE_AA)
    return im


def timeline_strip(grid, t, width, cols):
    T, N = grid.shape
    palette = np.array(list(STATES.values()), np.uint8)
    strip = palette[grid.T]                                   # N, T, 3
    strip = cv2.resize(strip, (width, N * ROW), interpolation=cv2.INTER_NEAREST)
    strip = strip.copy()  # playhead
    x = int(t / max(T - 1, 1) * (width - 1)); strip[:, x] = 255
    return strip


def render(clip, folder, output, fps=15):
    rgb, gt, pred, meta = load(clip, folder)
    T, H, W = rgb.shape[:3]; ids = pred['point_ids']; q = pred['queries'][:, 0].astype(int); cols = colors(len(ids))
    grid, err = states(gt, pred)
    output.mkdir(parents=True, exist_ok=True)
    font = cv2.FONT_HERSHEY_SIMPLEX
    legend_h = 22 + len(ids) * ROW
    hdr = 22
    canvas_w, canvas_h = 2 * W, hdr + H + legend_h
    frames_for_sheet = []
    video = output / 'panels.mp4'
    with imageio.get_writer(str(video), fps=fps, codec='libx264', quality=7, macro_block_size=None,
                            ffmpeg_params=['-threads', '2']) as writer:
        for t in range(T):
            left = panel(rgb[t], t, gt['tracks'], None, ids, q, cols, 'gt', gt['visible'], gt['visibility_labeled'])
            right = panel(rgb[t], t, pred['tracks'], pred['visible'], ids, q, cols, 'pred')
            canvas = np.zeros((canvas_h, canvas_w, 3), np.uint8)
            canvas[hdr:hdr + H, :W] = left; canvas[hdr:hdr + H, W:] = right
            cv2.putText(canvas, f'GT (mesh projection; ring=visible, grey=hidden, yellow x=unlabeled)', (4, 15), font, .4, (255, 255, 255), 1)
            cv2.putText(canvas, f'Prediction (square=visible, X=hidden) | export {t}/{T-1} | source {meta["source_frame_ids"][t]}', (W + 4, 15), font, .4, (255, 255, 255), 1)
            strip = timeline_strip(grid, t, canvas_w - 60, cols)
            y0 = hdr + H + 4
            canvas[y0:y0 + strip.shape[0], 60:] = strip
            for j, pid in enumerate(ids):
                cv2.putText(canvas, f'pt {pid}', (4, y0 + j * ROW + ROW - 3), font, .35, cols[j], 1)
            writer.append_data(canvas[:canvas_h - canvas_h % 2, :canvas_w - canvas_w % 2])
            if t in (0, T // 3, 2 * T // 3, T - 1): frames_for_sheet.append(canvas)
    cv2.imwrite(str(output / 'panels_contact.jpg'),
                cv2.cvtColor(np.concatenate([np.concatenate(frames_for_sheet[:2], 1), np.concatenate(frames_for_sheet[2:], 1)], 0), cv2.COLOR_RGB2BGR))

    # static figure: outcome timeline + pixel error per point
    fig, (a, b) = plt.subplots(2, 1, figsize=(12, 7), sharex=True, layout='constrained')
    a.imshow(np.array(list(STATES.values()), np.uint8)[grid.T], aspect='auto', interpolation='nearest', extent=[0, T, len(ids), 0])
    a.set_yticks(np.arange(len(ids)) + .5, [f'pt {i}' for i in ids]); a.set_title('Visibility agreement per point')
    a.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=np.array(v) / 255, label=k.replace('_', ' ')) for k, v in STATES.items() if k != 'before_query'],
             ncol=5, loc='upper center', bbox_to_anchor=(.5, -.02), frameon=False, fontsize=8)
    for j, pid in enumerate(ids): b.plot(err[:, j], color=np.array(cols[j]) / 255, lw=1, label=f'pt {pid}')
    b.set_ylabel(f'position error (px, {W}x{H} frame)'); b.set_xlabel('exported frame'); b.set_title('Error where GT is visible and labeled')
    b.legend(ncol=4, fontsize=8, frameon=False); [s.spines[['top', 'right']].set_visible(False) for s in (a, b)]
    fig.savefig(output / 'timeline.png', dpi=150); plt.close(fig)

    summary = dict(clip=meta.get('source_group'), frames=T,
                   per_point={str(pid): dict(median_error_px=float(np.nanmedian(err[:, j])) if np.isfinite(err[:, j]).any() else None,
                                             false_hidden_frames=int((grid[:, j] == list(STATES).index('false_hidden')).sum()),
                                             false_visible_frames=int((grid[:, j] == list(STATES).index('false_visible')).sum()))
                              for j, pid in enumerate(ids)})
    (output / 'summary.json').write_text(json.dumps(summary, indent=2))
    return video


def viewer_data(clip, folder):
    rgb, gt, pred, meta = load(clip, folder)
    grid, err = states(gt, pred)
    r = lambda a: np.where(np.isfinite(a), np.round(a, 2), np.nan).tolist()
    payload = dict(
        title=f'{meta.get("dataset", "")} {meta.get("source_group", clip.name)}', fps=15, T=int(rgb.shape[0]), H=int(rgb.shape[1]), W=int(rgb.shape[2]),
        subtitle=f'{folder.name} | {len(pred["point_ids"])} query points | GT: {meta.get("reference_kind", "")}',
        ids=[int(i) if str(i).lstrip('-').isdigit() else str(i) for i in pred['point_ids']], queries=pred['queries'][:, 0].astype(int).tolist(),
        source_frames=list(meta['source_frame_ids']), gt_tracks=r(gt['tracks']), pred_tracks=r(pred['tracks']),
        gt_visible=gt['visible'].tolist(), gt_labeled=(gt['visibility_labeled'] & gt['position_labeled']).tolist(),
        pred_visible=pred['visible'].tolist(), states=grid.tolist(), err=r(err))
    return rgb, json.dumps(payload).replace('NaN', 'null').encode()


def export_html(clip, folder, out, quality=80):
    """One self-contained HTML file (frames and tracks embedded) for hosting without a server."""
    rgb, data = viewer_data(clip, folder)
    frames = ['data:image/jpeg;base64,' + base64.b64encode(cv2.imencode('.jpg', cv2.cvtColor(np.ascontiguousarray(f), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()).decode() for f in rgb]
    page = (Path(__file__).resolve().parents[1] / 'templates' / 'clip_viewer.html').read_text()
    embed = '<script>window.CLIP_EMBED={data:' + data.decode() + ',frames:' + json.dumps(frames) + '};</script>'
    page = re.sub(r'<!doctype html>\s*<html[^>]*><head>|</head><body>|</body></html>', '', page, flags=re.I)
    page = page.replace('<main>', embed + '<main>', 1) if False else page.replace('<script>\nconst $=', embed + '<script>\nconst $=', 1)
    out.parent.mkdir(parents=True, exist_ok=True); out.write_text(page)
    return out


def serve(clip, folder, host='127.0.0.1', port=8765):
    rgb, data = viewer_data(clip, folder)
    page = (Path(__file__).resolve().parents[1] / 'templates' / 'clip_viewer.html').read_bytes()

    @functools.lru_cache(maxsize=256)
    def jpeg(i):
        return cv2.imencode('.jpg', cv2.cvtColor(np.ascontiguousarray(rgb[i]), cv2.COLOR_RGB2BGR), [cv2.IMWRITE_JPEG_QUALITY, 92])[1].tobytes()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def reply(self, body, kind, code=200):
            self.send_response(code); self.send_header('Content-Type', kind); self.send_header('Content-Length', str(len(body))); self.end_headers(); self.wfile.write(body)

        def do_GET(self):
            path = '/' + self.path.split('?')[0].lstrip('/')
            if path == '/': return self.reply(page, 'text/html; charset=utf-8')
            if path == '/api/data': return self.reply(data, 'application/json')
            if path.startswith('/frame/') and path.endswith('.jpg') and path[7:-4].isdigit() and int(path[7:-4]) < len(rgb):
                return self.reply(jpeg(int(path[7:-4])), 'image/jpeg')
            self.reply(b'not found', 'text/plain', 404)

    server = ThreadingHTTPServer((host, port), Handler)
    print(f'Viewer: http://{host}:{port}/   (Ctrl-C to stop)', flush=True)
    if host in ('127.0.0.1', 'localhost'):
        print(f'On a remote server, from your laptop run:  ssh -L {port}:localhost:{port} <user>@<this-host>  then open http://localhost:{port}/', flush=True)
    try: server.serve_forever()
    except KeyboardInterrupt: pass


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument('--clip', type=Path, required=True); p.add_argument('--prediction', type=Path, required=True)
    p.add_argument('--export', action='store_true', help='write mp4/png/json to --output instead of serving')
    p.add_argument('--html', type=Path, help='write one self-contained HTML file (frames embedded) instead of serving')
    p.add_argument('--output', type=Path); p.add_argument('--fps', type=int, default=15)
    p.add_argument('--host', default='127.0.0.1'); p.add_argument('--port', type=int, default=8765)
    a = p.parse_args()
    if a.html: print(export_html(a.clip, a.prediction, a.html), a.html.stat().st_size // 1024, 'KB')
    elif a.export:
        if not a.output: p.error('--export needs --output')
        print(render(a.clip, a.prediction, a.output, a.fps))
    else: serve(a.clip, a.prediction, a.host, a.port)
