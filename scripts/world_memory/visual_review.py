"""Declared-source GT/prediction overlays; visualization never changes predictions."""
from pathlib import Path
import cv2
import numpy as np
from .core import ROOT,read_json,write_json,sha256,code_version
from .generated_probes import GeneratedProbe
from .probes import pooled,ordered_bank_features


def project(points,metadata):
    local=(points-np.asarray(metadata['camera_position']))@np.asarray(metadata['camera_rotation']).reshape(3,3)
    depth=-local[...,2];focal=64/np.tan(np.deg2rad(metadata['camera_fovy'])/2)
    with np.errstate(divide='ignore',invalid='ignore'):
        uv=np.stack([focal*local[...,0]/depth+63.5,-focal*local[...,1]/depth+63.5],axis=-1)
    return uv,depth


def _load(folder):
    completion=read_json(folder/'completion.json')
    assert completion['status']=='completed' and sha256(folder/'predictions.npz')==completion['artifacts']['predictions.npz']
    with np.load(folder/'predictions.npz') as data:
        values={key:data[key].copy() for key in data.files}
    np.testing.assert_array_equal(values['source_frame_ids'],np.arange(32,96))
    return values,dict(path=str(folder),completion_sha256=sha256(folder/'completion.json'))


def make_review(config_path,output):
    config=read_json(config_path);root=ROOT/config['output'];output=Path(output);output.mkdir(parents=True,exist_ok=False)
    colors=[tuple(int(x) for x in color) for color in [(255,70,70),(70,255,70),(70,130,255),(255,200,50),
            (230,80,255),(50,230,230),(255,150,70),(160,200,255)]]
    artifacts=[];audits=[];selection=[]
    for kind in ['rigid','rope']:
        setting=config['cohorts'][kind];manifest=read_json(ROOT/setting['dataset_manifest'])
        sources=[s for s in manifest['sources'] if s['kind']==kind and s['split']=='test']
        selected=[min([s for s in sources if s['regime']==regime],key=lambda s:s['seed']) for regime in sorted({s['regime'] for s in sources})]
        probe_path=root/'e4/generated_probes'/kind/'seed0/occlusion/probes.pt';probe=GeneratedProbe(probe_path)
        for source in selected:
            selection.append(source);source_root=Path(source['output']);metadata=read_json(source_root/'metadata.json')
            assert sha256(source_root/'episode.npz')==metadata['episode_sha256']
            with np.load(source_root/'episode.npz') as data:
                clean=data['rgb_clean'][32:96].copy();truth=data['material_positions_3d'][32:96].copy()
                visible=data['point_visible_clean'][32:96].copy();known=data['visibility_known'][32:96].copy()
                saved_uv=data['projected_points_2d'][32:96].copy()
            uv,depth=project(truth,metadata);assert np.max(np.abs(uv-saved_uv))<1e-8
            with np.load(ROOT/setting['reference_features']/kind/'test'/source['regime']/f'seed{source["seed"]}'/'L0.npz') as data:prefix=data['latents'][23:32].copy()
            for length in [18,40]:
                native_folder=root/'e4/test_forecasts'/kind/'occlusion/trainseed0/sampling0/test'/source['regime']/f'seed{source["seed"]}'/f'L{length}'
                native,native_audit=_load(native_folder);audits.append(native_audit)
                features={'current':pooled(native['latents']),
                          'bank':ordered_bank_features(np.concatenate([prefix,native['latents']]))[9:]}
                observed=clean.copy();observed[:length,8:120,8:120]=127
                panels=[('Clean RGB / GT',clean,truth),('Masked RGB / GT reference',observed,truth)]
                for name,x in features.items():panels.append((f'Native {name} probe',native['rgb'],probe.predict(name,x)[:,:24].reshape(64,8,3)))
                for method in ['ff','gru','slots']:
                    folder=root/'e6/forecasts'/kind/f'seed0/{method}/test'/source['regime']/f'seed{source["seed"]}'/f'L{length}'
                    values,audit=_load(folder);audits.append(audit)
                    assert values['point_ids'].tolist()==metadata['point_ids']
                    panels.append((method.upper()+' state head',values['rgb'],values['xyz']))
                projections=[project(points,metadata) for _,_,points in panels]
                name=f'{kind}_{source["regime"]}_seed{source["seed"]}_L{length}'
                path=output/f'{name}.mp4';writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*'mp4v'),10,(1024,560))
                if not writer.isOpened():raise RuntimeError('Video encoder failed')
                try:
                    for frame in range(64):
                        canvas=np.full((560,1024,3),24,np.uint8)
                        for index,(title,images,_) in enumerate(panels):
                            row,col=divmod(index,4);tile=cv2.resize(images[frame],(256,256),interpolation=cv2.INTER_NEAREST).copy()
                            points,point_depth=projections[index]
                            for point in range(8):
                                xy=points[frame,point];gt=uv[frame,point]
                                if np.isfinite(gt).all() and np.max(np.abs(gt))<1024:
                                    cv2.circle(tile,tuple(np.rint((gt+.5)*2-.5).astype(int)),5,colors[point],1)
                                if point_depth[frame,point]>0 and np.isfinite(xy).all() and np.max(np.abs(xy))<1024:
                                    fill=-1 if index>=2 or (visible[frame,point] and known[frame,point]) else 1
                                    cv2.circle(tile,tuple(np.rint((xy+.5)*2-.5).astype(int)),3,colors[point],fill)
                            canvas[row*280+24:row*280+280,col*256:(col+1)*256]=tile
                            cv2.putText(canvas,f'{title} f{frame+32}',(col*256+3,row*280+17),cv2.FONT_HERSHEY_SIMPLEX,.36,(245,245,245),1,cv2.LINE_AA)
                        text=['Fixed selection: first test seed/regime','Model seed0, sampling0, L'+str(length),
                              'RGB burn-in0..31; generated32..95','No future RGB injected in WM arms',
                              'Ring: GT; dot: fixed-ID prediction','Position drawn regardless of confidence',
                              'GT is evaluator reference only','No pose alignment / nearest matching']
                        for line,value in enumerate(text):cv2.putText(canvas,value,(771,307+line*24),cv2.FONT_HERSHEY_SIMPLEX,.33,(240,240,240),1,cv2.LINE_AA)
                        writer.write(cv2.cvtColor(canvas,cv2.COLOR_RGB2BGR))
                        if frame==length:
                            poster=output/f'{name}.png';assert cv2.imwrite(str(poster),cv2.cvtColor(canvas,cv2.COLOR_RGB2BGR))
                finally:writer.release()
                capture=cv2.VideoCapture(str(path));count=0
                while True:
                    ok,_=capture.read()
                    if not ok:break
                    count+=1
                fps=capture.get(cv2.CAP_PROP_FPS);capture.release();assert count==64 and abs(fps-10)<.01
                artifacts.extend([dict(path=str(path),sha256=sha256(path),decoded_frames=count,fps=fps),dict(path=str(poster),sha256=sha256(poster))])
    write_json(output/'report.json',dict(status='completed',selection_rule='Lowest numeric test physical seed in every regime/kind; modelseed0 sampling0; L18/L40; no error-based selection',
               selected_sources=selection,artifacts=artifacts,input_audits=audits,code=code_version(),
               interpretation='Illustrations only, not independent evidence of method superiority; all source-level numerical comparisons use complete test sets'))
