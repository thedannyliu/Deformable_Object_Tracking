"""Lift frozen 2D predictions with cached geometry; no reference used to infer depth."""
from tracking_benchmark import repository_relative_path
import argparse
import csv
import hashlib
import json
from pathlib import Path
import numpy as np
from tracking_benchmark.core.geometry_bridge import project, resize_matrix, transform_uv

ROOT = Path(__file__).resolve().parents[2]


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def sample_depth(depth, uv):
    """Exact bilinear sampling, no extrapolation, invalid contributing pixels rejected."""
    h, w = depth.shape
    inside = np.isfinite(uv).all(-1) & (uv[:, 0] >= 0) & (uv[:, 0] <= w-1) & (uv[:, 1] >= 0) & (uv[:, 1] <= h-1)
    xy = np.where(inside[:, None], uv, 0)
    x, y = np.floor(xy).astype(int).T
    x1, y1 = np.minimum(x+1, w-1), np.minimum(y+1, h-1)
    ax, ay = (xy - np.c_[x, y]).T
    weights = np.c_[(1-ax)*(1-ay), ax*(1-ay), (1-ax)*ay, ax*ay]
    vals = np.c_[depth[y, x], depth[y, x1], depth[y1, x], depth[y1, x1]]
    valid = inside & np.all((np.isfinite(vals) & (vals > 0)) | (weights == 0), axis=1)
    sampled = np.sum(np.where(weights > 0, vals, 0)*weights, axis=1)
    sampled[~valid] = np.nan
    relative_span = (np.max(vals, axis=1)-np.min(vals, axis=1))/np.maximum(sampled, 1e-12)
    return sampled, valid, relative_span


def lift_sequence(tracks, depths, intrinsics, extrinsics, source_wh):
    t, n, _ = tracks.shape
    a = resize_matrix(source_wh, [depths.shape[2], depths.shape[1]])
    uv = transform_uv(tracks, a)
    xyz = np.full((t, n, 3), np.nan, np.float64)
    zs = np.full((t, n), np.nan)
    valid = np.zeros((t, n), bool)
    spans = zs.copy()
    for frame in range(t):
        zs[frame], valid[frame], spans[frame] = sample_depth(depths[frame], uv[frame])
        pix = np.c_[uv[frame], np.ones(n)]
        cam = np.linalg.solve(intrinsics[frame], pix.T).T * zs[frame, :, None]
        c2w = np.linalg.inv(extrinsics[frame])
        xyz[frame] = cam @ c2w[:3, :3].T + c2w[:3, 3]
    projected, _ = project(xyz, intrinsics, extrinsics)
    roundtrip = transform_uv(projected, np.linalg.inv(a))
    return xyz, zs, valid, spans, roundtrip


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--output', default='results/3d_audit/six_clip_lifting')
    a = p.parse_args()
    out = ROOT / a.output
    out.mkdir(parents=True, exist_ok=True)
    report = json.loads((ROOT/'results/common_metrics.json').read_text())
    rows, provenance = [], []
    for method in report['methods']:
        if method['id'] not in ['alltracker', 'cotracker3_online']:
            continue
        for clip, detail in method['details'].items():
            source = ROOT/detail['run']
            gm_candidates = list((ROOT/'results').glob(f'{clip}_vggt_*/geometry.json'))
            assert len(gm_candidates) == 1, gm_candidates
            gp = gm_candidates[0]
            gm = json.loads(gp.read_text())
            meta = json.loads((source/'run.json').read_text())
            for key in ['protocol_id', 'source_sha256', 'clip_id']:
                assert gm['input_metadata'][key] == meta['input_metadata'][key]
            with np.load(source/'predictions.npz') as f:
                pred = {key: f[key] for key in f.files}
            geometry = np.load(gp.parent/'geometry.npz')
            assert gm['frames'] == len(pred['tracks'])
            xyz, z, valid, span, reproj = lift_sequence(pred['tracks'], geometry['depths'], geometry['intrinsics'], geometry['extrinsics'], meta['input_wh'])
            err = np.linalg.norm(reproj-pred['tracks'], axis=-1)
            dst = out/clip/method['id']
            dst.mkdir(parents=True, exist_ok=True)
            assert not (dst/'predictions.npz').exists(), 'Refusing to overwrite a completed run'
            np.savez_compressed(dst/'predictions.npz', **pred, coords_world=xyz, sampled_depth=z, depth_valid=valid, depth_relative_span=span)
            m = dict(meta, model=meta['model']+' + cached VGGT lifting', geometry_cache=str(repository_relative_path(gp.parent, ROOT)),
                     world_units='uncalibrated VGGT units; not verified meters', source_run=str(repository_relative_path(source, ROOT)),
                     accuracy_status='2D metrics inherited exactly; no independent 3D ground truth',
                     occlusion_policy='surface depth sampled without GT; hidden-point coordinates are not validated; evaluate 3D visible-only when reference exists')
            (dst/'run.json').write_text(json.dumps(m, indent=2))
            postquery = np.arange(len(z))[:, None] > pred['queries'][:, 0]
            gt_visible = np.zeros_like(valid)
            ids = {str(x): i for i, x in enumerate(pred['point_ids'])}
            reference = ROOT/report['clips'][clip]['reference']
            with reference.open() as f:
                for r in csv.DictReader(f):
                    if r['role'] == 'object' and r['state'] == 'visible' and r['position_labeled'].lower() == 'true':
                        gt_visible[int(r['frame_id']), ids[r['point_id']]] = True
            gt_visible &= postquery
            row = dict(clip=clip, group='rigid' if clip.startswith('rigid_') else 'deformable', method=method['id'],
                       output=str(repository_relative_path(dst, ROOT)), point_count=z.shape[1], frame_count=z.shape[0],
                       depth_valid_postquery=float(valid[postquery].mean()),
                       annotated_visible_count=int(gt_visible.sum()),
                       depth_valid_at_annotated_visible=float(valid[gt_visible].mean()),
                       high_depth_span_at_annotated_visible=float((span[gt_visible] > .05).mean()),
                       roundtrip_max_px=float(np.nanmax(err)),
                       delta_avg_2d=method['per_clip'][clip]['delta_avg'],
                       average_jaccard_2d=method['per_clip'][clip]['average_jaccard'])
            assert row['roundtrip_max_px'] < 1e-3
            rows.append(row)
            provenance.append(dict(clip=clip, method=method['id'], prediction_sha256=sha(source/'predictions.npz'),
                                   geometry_sha256=sha(gp.parent/'geometry.npz'), query_sha256=meta['query_sha256'],
                                   reference_sha256=sha(reference)))
            print(json.dumps(row), flush=True)
    assert len(rows) == 12, f'Expected 6 clips x 2 trackers, found {len(rows)}'
    docs = ROOT/'docs/experiments/2026-09-16'
    docs.mkdir(parents=True, exist_ok=True)
    for dest in [out, docs]:
        (dest/'six_clip_lifting.json').write_text(json.dumps(dict(results=rows, provenance=provenance,
            interpretation='Lifting adds estimated 3D coordinates, not 3D ground truth. Round-trip is an implementation check, not accuracy.'), indent=2))
        with (dest/'six_clip_lifting.csv').open('w') as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)


if __name__ == '__main__':
    main()
