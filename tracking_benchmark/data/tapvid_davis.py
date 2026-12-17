"""Official DAVIS First queries and point-independent inference inputs."""
import argparse
import io
import os
from pathlib import Path
import pickle
import re
import zipfile
import numpy as np
from PIL import Image
from tracking_benchmark.core.io import ROOT, sha, write_json

PROTOCOL='tapvid-davis-first-pointwise-fixed-support-v1'


def link(source,destination):
    destination.parent.mkdir(parents=True,exist_ok=True)
    if destination.exists():
        if sha(source)!=sha(destination):raise ValueError('Existing prepared input differs')
        return
    try:os.link(source,destination)
    except OSError:
        import shutil
        shutil.copy2(source,destination)


def load_release(archive):
    """Only load the trusted official archive selected by the download step."""
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None:raise ValueError('Corrupt DAVIS archive')
        names=[n for n in z.namelist() if n.endswith('tapvid_davis.pkl')]
        if len(names)!=1:raise ValueError('Expected one official DAVIS pickle')
        with z.open(names[0]) as source:
            return pickle.load(source)


def decode_video(value):
    frames=np.asarray(value)
    if frames.dtype==np.uint8 and frames.ndim==4 and frames.shape[-1]==3:pass
    else:frames=np.stack([np.array(Image.open(io.BytesIO(v)).convert('RGB')) for v in value])
    if frames.shape[1:3]!=(256,256):
        import mediapy
        frames=mediapy.resize_video(frames,(256,256))
    if frames.dtype!=np.uint8:raise ValueError('Expected uint8 DAVIS video')
    return frames


def first_queries(item):
    frames=decode_video(item['video']);occ=np.asarray(item['occluded'],bool)
    points=np.asarray(item['points'],np.float32)*np.array([256,256],np.float32)
    if points.shape!=(len(occ),len(frames),2) or occ.ndim!=2:raise ValueError('DAVIS trajectory shape mismatch')
    ids=np.flatnonzero((~occ).any(1))
    # TAP-Vid First uses the earliest visible frame of each retained point.
    starts = (~occ[ids]).argmax(axis=1)
    queries = np.column_stack((starts, points[ids, starts])).astype(np.float32)
    selected=points[ids]
    if not np.isfinite(queries).all() or not ((queries[:,1:]>=0)&(queries[:,1:]<256)).all():
        raise ValueError('Official query outside image; refusing clipping or query removal')
    return frames,selected,occ[ids],queries,ids


def supports():
    # No annotation coordinates, trajectories, or visibility determine these seeds.
    return np.array([[x,y] for y in [32.,96.,160.,224.] for x in [32.,96.,160.,224.]],np.float32)


def prepare_video(root,name,item,release_sha):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+',name):raise ValueError('Unsafe released video name')
    frames,tracks,occ,queries,ids=first_queries(item)
    folder=root/'data/davis_first/videos'/name;folder.mkdir(parents=True,exist_ok=True)
    np.save(folder/'rgb.npy',frames)
    np.savez_compressed(folder/'gt.npz',tracks=tracks.transpose(1,0,2),visible=~occ.T,
        visibility_labeled=np.ones(occ.T.shape,bool),position_labeled=np.isfinite(tracks).all(-1).T,
        point_ids=ids.astype(str),queries=queries)
    info=dict(name=name,frames=len(frames),points=len(ids),point_ids=ids.astype(str).tolist(),
              queries=queries.tolist(),starts=sorted(set(queries[:,0].astype(int).tolist())),release_sha256=release_sha)
    write_json(folder/'video.json',info)
    return info


def prepare_clip(root, video, index):
    master = root / 'data/davis_first/videos' / video['name']
    point_id = video['point_ids'][index]
    start, x, y = video['queries'][index]
    folder = root / 'data/davis_first/inputs' / f"{video['name']}__point_{point_id}_support"
    folder.mkdir(parents=True, exist_ok=True)
    link(master / 'rgb.npy', folder / 'rgb.npy')
    identity = dict(clip_id=folder.name, protocol_id=PROTOCOL, source_sha256=video['release_sha256'])
    points = [str(point_id)] + [f'support:{i}' for i in range(16)]
    write_json(folder / 'metadata.json', dict(**identity, dataset='TAP-Vid-DAVIS',
          source_group=video['name'], frames=video['frames'], working_wh=[256, 256], point_ids=points))
    xy = np.vstack(([x, y], supports()))
    write_json(folder / 'queries.json', [dict(**identity, point_id=pid, frame_id=int(start),
          x=float(u), y=float(v)) for pid, (u, v) in zip(points, xy)])
    return folder


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path, help='Trusted official TAP-Vid DAVIS zip')
    parser.add_argument('video')
    parser.add_argument('--index', type=int, default=0)
    args = parser.parse_args()
    item = load_release(args.archive)[args.video]
    video = prepare_video(ROOT, args.video, item, sha(args.archive))
    print(prepare_clip(ROOT, video, args.index))
