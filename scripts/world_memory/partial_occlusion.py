"""Small frozen-weight official PushT input-occlusion pilot, isolated from E0--E6."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import time

import cv2
import numpy as np

from .core import ROOT, code_version, read_json, runtime, sha256, snapshot_package, write_json


def mask_image(image, bounds):
    result = np.array(image, copy=True)
    if bounds is not None:
        y0, y1 = bounds
        if not 0 <= y0 < y1 <= image.shape[0]:
            raise ValueError('Invalid horizontal bar')
        result[y0:y1] = 0
    return result


def object_proxy(rgb):
    """Magenta pixel heuristic for input-coverage illustration, NOT material GT."""
    r, g, b = rgb.astype(float).transpose(3, 0, 1, 2) / 255
    return (r-g > .10) & (b-g > .08) & (r > .35)


def cases(config):
    result = []
    for source in config['sources']:
        for condition in config['conditions']:
            bounds = None
            if condition.startswith('p1_') and condition != 'p1_clean':
                h = source['heights'][['p1_narrow', 'p1_medium', 'p1_wide'].index(condition)]
                bounds = [source['center_y']-h//2, source['center_y']+(h+1)//2]
            result.append(dict(id=f"episode{source['episode']}_{condition}", episode=source['episode'],
                               frames=source['frames'], condition=condition, bounds_y=bounds))
    return result


def movie(path, panels, titles, frame_ids, timestamps, fps, ffmpeg, footer):
    # Nearest-neighbor enlargement makes original 128px evidence explicit.
    size = (len(panels)*384, 440)
    command = [str(ffmpeg), '-v', 'error', '-nostdin', '-y', '-f', 'rawvideo', '-pix_fmt', 'rgb24',
               '-s', f'{size[0]}x{size[1]}', '-r', str(fps), '-i', '-', '-an', '-c:v', 'libx264',
               '-crf', '20', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', str(path)]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    try:
        for i, frame in enumerate(frame_ids):
            canvas = np.full((size[1], size[0], 3), 247, np.uint8)
            for col, (images, title) in enumerate(zip(panels, titles)):
                x = col*384
                canvas[28:412, x:x+384] = cv2.resize(images[i], (384,384), interpolation=cv2.INTER_NEAREST)
                cv2.putText(canvas, title, (x+6,19), cv2.FONT_HERSHEY_SIMPLEX,.43,(20,20,20),1)
            text = f'f{frame}  source time {timestamps[i]-timestamps[0]:.2f}s | {footer}'
            cv2.putText(canvas, text, (6,432), cv2.FONT_HERSHEY_SIMPLEX,.40,(20,20,20),1)
            process.stdin.write(canvas.tobytes())
    finally:
        process.stdin.close()
        status = process.wait()
    if status:
        raise RuntimeError(f'ffmpeg exited {status}')


def plan(config_path, output, ffmpeg):
    from .data import load_episode
    output = Path(output).resolve()
    output.mkdir(parents=True, exist_ok=False)
    config = read_json(config_path)
    if config['mask_rgb'] != [0,0,0] or config['history'] != 9:
        raise ValueError('This pilot requires black bars and official history9')
    manifest = dict(config=config, cases=cases(config), code=code_version(),
                    config_sha256=sha256(config_path), sources={}, models={})
    for name in ['checkpoints/best.ckpt', '.hydra/config.yaml']:
        path = ROOT/'checkpoints/iws/pusht_cam1'/name
        manifest['models'][name] = sha256(path)
    preview = output/'input_previews'
    preview.mkdir()
    for source in config['sources']:
        ep = load_episode('pusht', source['episode'])
        manifest['sources'][str(source['episode'])] = ep.metadata
        ids = np.arange(source['frames'])
        rgb = ep.rgb[ids]
        variants = [c for c in manifest['cases'] if c['episode'] == source['episode'] and c['bounds_y']]
        panels = [rgb]+[np.stack([mask_image(im,c['bounds_y']) for im in rgb]) for c in variants]
        movie(preview/f"episode{source['episode']}_inputs.mp4",panels,
              ['Real reference']+[f"{c['condition']} rows {c['bounds_y']}" for c in variants], ids,
              ep.timestamps[ids],config['fps'],ffmpeg,'INPUT DESIGN PREVIEW / NO MODEL OUTPUT')
        cv2.imwrite(str(preview/f"episode{source['episode']}_inputs.png"),cv2.cvtColor(
            np.concatenate([p[min(50,len(p)-1)] for p in panels],axis=1),cv2.COLOR_RGB2BGR))
    write_json(output/'manifest.json',manifest)
    snapshot_package(output/'code')


def run(manifest_path, shard, shards):
    import torch
    from .data import load_episode
    from .iws import IWSAdapter
    manifest_path = Path(manifest_path).resolve()
    root = manifest_path.parent
    manifest = read_json(manifest_path)
    config = manifest['config']
    if code_version()['package_sha256'] != manifest['code']['package_sha256']:
        raise ValueError('Run from frozen code')
    adapter = IWSAdapter('pusht')
    assert adapter.metadata['checkpoint_sha256'] == manifest['models']['checkpoints/best.ckpt']
    assert adapter.metadata['config_sha256'] == manifest['models']['.hydra/config.yaml']
    selected = [c for i,c in enumerate(manifest['cases']) if i%shards == shard]
    worker = root/f'worker_{shard}of{shards}.json'
    completed = []
    for spec in selected:
        target = root/'runs'/spec['id']
        if target.exists():
            raise ValueError(f'Preserve existing attempt: {target}')
        target.mkdir(parents=True)
        write_json(target/'status.json',dict(status='running',spec=spec,**runtime()))
        try:
            ep = load_episode('pusht',spec['episode'])
            assert ep.metadata == manifest['sources'][str(spec['episode'])]
            n = spec['frames']; ids = np.arange(n)
            observed = np.stack([mask_image(im,spec['bounds_y']) for im in ep.rgb[:n]])
            counts = dict(adapter.counts); started = time.perf_counter()
            bank = adapter.encode(observed[0])[:,None]
            # t=0 is a privileged reconstruction, excluded from prediction scores.
            predicted = [adapter.decode(bank[:,0],config['seed'],0)]
            latent = [bank[0,0].cpu().numpy()]; trace = []
            for t in range(1,n):
                bank = bank[:,-config['history']:]
                first = t-bank.shape[1]
                z = adapter.step(bank,ep.conditioning[first:t+1],config['seed'],t)
                predicted.append(adapter.decode(z[:,0],config['seed'],t))
                latent.append(z[0,0].cpu().numpy())
                # RGB(t) arrives only AFTER saving prediction(t).
                update = z if spec['condition']=='native_clean' else adapter.encode(observed[t])[:,None]
                trace.append(dict(prediction_frame=t,history_frames=list(range(first,t)),
                                  conditioning_frames=list(range(first,t+1)),
                                  current_observation_injected_after_prediction=spec['condition']!='native_clean'))
                bank = torch.cat([bank,update],dim=1)[:,-config['history']:]
                if t%40==0:
                    print(spec['id'],t,flush=True)
            torch.cuda.synchronize()
            predicted = np.asarray(predicted)
            assert predicted.shape == ep.rgb[:n].shape and np.isfinite(predicted).all()
            np.save(target/'predicted_rgb.npy',predicted)
            np.save(target/'observed_rgb.npy',observed)
            np.savez_compressed(target/'predictions.npz',latents=np.asarray(latent),source_frame_ids=ids,
                                conditioning=ep.conditioning[:n],timestamps=ep.timestamps[:n])
            record = dict(spec=spec,model=adapter.metadata,source=ep.metadata,code=manifest['code'],
                          temporal_protocol='native_frame0_only' if spec['condition']=='native_clean' else 'P1_predict_then_observe',
                          privileged_frame0_reconstruction_excluded_from_scores=True,timeline=trace,
                          seed=config['seed'],elapsed_seconds=time.perf_counter()-started,
                          operation_counts={k:adapter.counts[k]-counts.get(k,0) for k in adapter.counts},**runtime())
            write_json(target/'run.json',record)
            write_json(target/'completion.json',dict(status='completed',artifacts={
                name:sha256(target/name) for name in ['predicted_rgb.npy','observed_rgb.npy','predictions.npz','run.json']}))
            write_json(target/'status.json',dict(status='completed',spec=spec,**runtime()))
        except Exception as error:
            write_json(target/'status.json',dict(status='failed',error=str(error),spec=spec,**runtime()))
            raise
        completed.append(spec['id'])
        write_json(worker,dict(status='running',completed=completed,planned=len(selected),**runtime()))
        print('COMPLETED',spec['id'],flush=True)
    write_json(worker,dict(status='completed',completed=completed,planned=len(selected),**runtime()))


def render(manifest_path, output, ffmpeg):
    """CPU report validates inputs, temporal alignment, counts, hashes and videos."""
    from .data import load_episode
    manifest_path = Path(manifest_path).resolve()
    root = manifest_path.parent; manifest = read_json(manifest_path)
    output = Path(output); output.mkdir(parents=True,exist_ok=False)
    rows = []
    for spec in manifest['cases']:
        target = root/'runs'/spec['id']; completion = read_json(target/'completion.json')
        assert completion['status'] == 'completed'
        assert all(sha256(target/name)==digest for name,digest in completion['artifacts'].items())
        record = read_json(target/'run.json'); n=spec['frames']
        native = spec['condition']=='native_clean'
        assert record['operation_counts']['encoder'] == (1 if native else n)
        assert record['operation_counts']['dynamics'] == n-1
        assert record['operation_counts']['decoder'] == 3*n
        assert record['operation_counts']['attention'] > 0
        for trace in record['timeline']:
            t=trace['prediction_frame']
            assert max(trace['history_frames'])==t-1
            assert trace['conditioning_frames']==list(range(trace['history_frames'][0],t+1))
            assert trace['current_observation_injected_after_prediction'] != native
        ep=load_episode('pusht',spec['episode']); reference=ep.rgb[:n]
        observed=np.load(target/'observed_rgb.npy'); predicted=np.load(target/'predicted_rgb.npy')
        assert np.array_equal(observed,np.stack([mask_image(im,spec['bounds_y']) for im in reference]))
        assert predicted.shape==reference.shape and np.isfinite(predicted).all()
        with np.load(target/'predictions.npz') as z:
            assert np.array_equal(z['source_frame_ids'],np.arange(n))
            assert np.array_equal(z['conditioning'],ep.conditioning[:n])
            assert np.array_equal(z['timestamps'],ep.timestamps[:n])
            assert np.isfinite(z['latents']).all()
        pixel_mask=np.zeros((128,128),bool)
        if spec['bounds_y']:pixel_mask[slice(*spec['bounds_y'])]=True
        proxy=object_proxy(reference); denominator=proxy.sum((1,2))
        fraction=np.divide((proxy&pixel_mask).sum((1,2)),denominator,
                           out=np.zeros(n,dtype=float),where=denominator>0)
        clean_error=(predicted.astype(float)-reference/255.)**2
        observed_error=(predicted.astype(float)-observed/255.)**2
        name=spec['id']+'.mp4'
        displayed_input = np.repeat(observed[:1],n,axis=0) if native else observed
        input_title = 'ONLY real input: frame0 (held here)' if native else 'Obs(t): injected AFTER prediction'
        movie(output/name,[reference,displayed_input,np.clip(predicted*255,0,255).astype(np.uint8)],
              ['Real reference (not model input at t)',input_title, 'IWS raw prediction(t) / f0=AE'],
              np.arange(n),ep.timestamps[:n],manifest['config']['fps'],ffmpeg,
              f"{spec['id']} / seed0 / {'frame0 only' if native else 'P1 history9'}")
        cap=cv2.VideoCapture(str(output/name)); decoded=0
        while True:
            ok,frame=cap.read()
            if not ok:break
            assert frame.shape[:2]==(440,1152);decoded+=1
        cap.release();assert decoded==n
        keyframe=min(70,n-1)
        cv2.imwrite(str(output/(spec['id']+'.png')),cv2.cvtColor(np.concatenate([
            reference[keyframe],observed[keyframe],np.clip(predicted[keyframe]*255,0,255).astype(np.uint8)
        ],axis=1),cv2.COLOR_RGB2BGR))
        row=dict(**spec,frames_scored=n-1,source_timestamp_delta_median=float(np.median(np.diff(ep.timestamps[:n]))),
                 video_fps=manifest['config']['fps'],video=name,video_sha256=sha256(output/name),decoded_frames=decoded,
                 mse_clean=float(clean_error[1:].mean()),mse_observed_target=float(observed_error[1:].mean()),
                 mse_outside_bar=float(clean_error[1:,~pixel_mask].mean()),
                 proxy_coverage_max=float(fraction.max()),proxy_coverage_mean=float(fraction.mean()),
                 proxy_partial_frames=int(((fraction>0)&(fraction<.99)&(denominator>0)).sum()),
                 proxy_full_frames=int(((fraction>=.99)&(denominator>0)).sum()),
                 proxy_unknown_frames=int((denominator==0).sum()),operation_counts=record['operation_counts'])
        np.savez_compressed(output/(spec['id']+'_diagnostics.npz'),source_frame_ids=np.arange(n),
                            magenta_proxy_pixels=denominator,proxy_occluded_fraction=fraction,
                            per_frame_mse_clean=clean_error.mean((1,2,3)),per_frame_mse_observed=observed_error.mean((1,2,3)))
        rows.append(row)
    overview_videos=[]
    for source in manifest['config']['sources']:
        ep=load_episode('pusht',source['episode']);n=source['frames']
        conditions=['p1_clean','p1_narrow','p1_medium','p1_wide']
        panels=[ep.rgb[:n]]+[np.clip(np.load(root/'runs'/f"episode{source['episode']}_{c}"/'predicted_rgb.npy')*255,0,255).astype(np.uint8) for c in conditions]
        name=f"episode{source['episode']}_all_predictions.mp4"
        movie(output/name,panels,['Real reference']+['P1 clean','P1 narrow','P1 medium','P1 wide'],
              np.arange(n),ep.timestamps[:n],manifest['config']['fps'],ffmpeg,
              'P1: predicted BEFORE current real RGB injected / frozen official weights / f0=AE')
        cap=cv2.VideoCapture(str(output/name));decoded=0
        while True:
            ok,frame=cap.read()
            if not ok:break
            assert frame.shape[:2]==(440,1920);decoded+=1
        cap.release();assert decoded==n
        overview_videos.append(dict(episode=source['episode'],video=name,decoded_frames=decoded,sha256=sha256(output/name)))
    write_json(output/'report.json',dict(status='completed',rows=rows,overview_videos=overview_videos,independent_development_sources=2,
               sampling_seeds=[0],manifest_sha256=sha256(manifest_path),audit_code_sha256=sha256(__file__),
               limitations=manifest['config']['interpretation'],
               coverage_metric='Fraction of visible magenta-color proxy pixels erased by fixed bar; not physical visibility or material GT. Zero proxy denominator is unknown.'))


def main():
    parser=argparse.ArgumentParser(__doc__); parser.add_argument('mode',choices=['plan','run','render'])
    parser.add_argument('--config');parser.add_argument('--manifest');parser.add_argument('--output')
    parser.add_argument('--ffmpeg');parser.add_argument('--shard',type=int,default=0);parser.add_argument('--shards',type=int,default=1)
    args=parser.parse_args()
    if args.mode=='plan':plan(args.config,args.output,args.ffmpeg)
    elif args.mode=='run':run(args.manifest,args.shard,args.shards)
    else:render(args.manifest,args.output,args.ffmpeg)


if __name__=='__main__':main()
