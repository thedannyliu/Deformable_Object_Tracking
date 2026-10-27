"""Declared-source GT/prediction overlays; visualization never changes predictions."""
from pathlib import Path
import cv2
import numpy as np
import subprocess
from .core import ROOT,read_json,write_json,sha256,code_version
from .generated_probes import GeneratedProbe
from .probes import pooled,ordered_bank_features


def _h264(path,frames,ffmpeg):
    """Browser-compatible preview; analysis always uses original lossless arrays."""
    assert not path.exists();iterator=iter(frames);first=next(iterator);height,width=first.shape[:2]
    command=[str(ffmpeg),'-hide_banner','-loglevel','error','-f','rawvideo','-pixel_format','rgb24',
             '-video_size',f'{width}x{height}','-framerate','10','-i','pipe:0','-an','-c:v','libx264',
             '-preset','medium','-crf','18','-pix_fmt','yuv420p','-movflags','+faststart','-threads','2',str(path)]
    count=0
    with path.with_suffix('.ffmpeg.log').open('wb') as log:
        process=subprocess.Popen(command,stdin=subprocess.PIPE,stdout=subprocess.DEVNULL,stderr=log)
        try:
            process.stdin.write(first.tobytes());count=1
            for frame in iterator:
                assert frame.shape==first.shape and frame.dtype==np.uint8
                process.stdin.write(frame.tobytes());count+=1
        finally:process.stdin.close()
        assert process.wait()==0,f'Encoder failed: {path.with_suffix(".ffmpeg.log")}'
    capture=cv2.VideoCapture(str(path));decoded=0
    while True:
        ok,frame=capture.read()
        if not ok:break
        assert frame.shape[:2]==(height,width);decoded+=1
    fps=capture.get(cv2.CAP_PROP_FPS);capture.release()
    assert decoded==count and abs(fps-10)<.01
    return dict(path=path.name,sha256=sha256(path),decoded_frames=decoded,fps=fps,codec='H264 yuv420p,CRF18 preview',command=command)


def _tile(image,title,footer=None):
    panel=np.full((304,256,3),22,np.uint8)
    panel[24:280]=cv2.resize(image,(256,256),interpolation=cv2.INTER_NEAREST)
    cv2.putText(panel,title,(4,16),cv2.FONT_HERSHEY_SIMPLEX,.38,(245,245,245),1,cv2.LINE_AA)
    if footer:cv2.putText(panel,footer,(4,297),cv2.FONT_HERSHEY_SIMPLEX,.31,(230,230,230),1,cv2.LINE_AA)
    return panel


def make_explanatory_videos(config_path,output,ffmpeg):
    """Same-source L0/L18/L40 native forecasts, with clearly labelled GT references."""
    config=read_json(config_path);root=ROOT/config['output'];output=Path(output);output.mkdir(parents=True,exist_ok=False)
    ffmpeg=Path(ffmpeg).resolve();assert ffmpeg.is_file()
    report=dict(status='running',selection='Lowest numeric TEST contact seed/kind, trainingseed0, sampling0, occlusion-trained IWS; fixed before visual review',
                config_sha256=sha256(config_path),ffmpeg_sha256=sha256(ffmpeg),
                ffmpeg_version=subprocess.check_output([str(ffmpeg),'-version'],text=True).splitlines()[0],cases=[],code=code_version())
    for kind in ['rigid','rope']:
        setting=config['cohorts'][kind];manifest=read_json(ROOT/setting['dataset_manifest'])
        source=min((s for s in manifest['sources'] if s['kind']==kind and s['split']=='test' and s['regime']=='contact'),key=lambda s:s['seed'])
        folder=Path(source['output']);meta=read_json(folder/'metadata.json');assert sha256(folder/'episode.npz')==meta['episode_sha256']
        with np.load(folder/'episode.npz') as data:
            clean=data['rgb_clean'][:96].copy();truth=data['material_positions_3d'][32:96].copy();gt31=data['material_positions_3d'][31].copy()
        feature=ROOT/setting['reference_features']/kind/'test'/source['regime']/f'seed{source["seed"]}'/'L0.npz'
        assert sha256(feature)==read_json(feature.with_suffix('.json'))['sha256']
        with np.load(feature) as data:prefix=data['latents'][23:32].copy()
        probe_path=root/'e4/generated_probes'/kind/'seed0/occlusion/probes.pt';probe=GeneratedProbe(probe_path)
        case=dict(kind=kind,source=source,source_sha256=meta['episode_sha256'],point_ids=meta['point_ids'],
                  generated_probe_sha256=sha256(probe_path),dependencies=[],videos=[],figures=[],missing_memory_examples=[])
        videos={};errors={};point_predictions={}
        for length in [0,18,40]:
            prediction=root/'e4/test_forecasts'/kind/'occlusion/trainseed0/sampling0/test'/source['regime']/f'seed{source["seed"]}'/f'L{length}'
            values,audit=_load(prediction);case['dependencies'].append(audit)
            videos[length]=np.concatenate([clean[:32],values['rgb']])
            features=ordered_bank_features(np.concatenate([prefix,values['latents']]))[9:]
            points=probe.predict('bank',features)[:,:24].reshape(64,8,3);point_predictions[length]=points
            errors[f'native_bank_L{length}']=np.minimum(np.linalg.norm(points-truth,axis=-1)/meta['scale_m'],1).mean(1)
            def single_frames(length=length):
                for frame,image in enumerate(videos[length]):
                    mode='OBSERVED PREFIX' if frame<32 else 'GENERATED FORECAST'
                    scheduled=32<=frame<32+length
                    yield _tile(image,f'{kind} M-occ / L{length} / f{frame}',f'{mode} | occ bit {int(scheduled)}')
            case['videos'].append(_h264(output/f'{kind}_native_L{length}.mp4',single_frames(),ffmpeg))
        masked=clean.copy();masked[32:50,8:120,8:120]=127
        def comparisons():
            for frame in range(96):
                note=np.full((304,256,3),22,np.uint8)
                lines=[f'{kind}, contact source {source["seed"]}','Model: M-occ, trainseed0','Sampling seed0, 10Hz',
                       'Frames0..31: observed','Frames32..95: generated','No real future RGB injected',
                       'L18 bit ON:32..49','L40 bit ON:32..71','GT panels: evaluator only']
                for index,line in enumerate(lines):cv2.putText(note,line,(5,24+index*27),cv2.FONT_HERSHEY_SIMPLEX,.35,(240,240,240),1,cv2.LINE_AA)
                tiles=[_tile(clean[frame],f'GT clean / f{frame}','Evaluator reference after31'),
                       _tile(videos[0][frame],f'WM native L0 / f{frame}','Same checkpoint and prefix'),
                       _tile(videos[18][frame],f'WM native L18 / f{frame}','Pixels are generated, not masked'),
                       _tile(masked[frame],f'GT expected mask L18 / f{frame}','Reference only, not injected'),
                       _tile(videos[40][frame],f'WM native L40 / f{frame}','Different announced schedule'),note]
                yield np.concatenate([np.concatenate(tiles[:3],axis=1),np.concatenate(tiles[3:],axis=1)],axis=0)
        case['videos'].append(_h264(output/f'{kind}_native_comparison.mp4',comparisons(),ffmpeg))
        memory=[]
        for method in ['ff','gru','slots']:
            prediction=root/'e6/forecasts'/kind/f'seed0/{method}/test'/source['regime']/f'seed{source["seed"]}'/'L18'
            if not (prediction/'completion.json').exists():case['missing_memory_examples'].append(method);continue
            values,audit=_load(prediction);assert values['point_ids'].tolist()==meta['point_ids'];case['dependencies'].append(audit)
            memory.append((method,np.concatenate([clean[:32],values['rgb']]),values['xyz']))
            errors[method+'_L18']=np.minimum(np.linalg.norm(values['xyz']-truth,axis=-1)/meta['scale_m'],1).mean(1)
        if len(memory)==3:
            palette=[(255,70,70),(70,255,70),(70,130,255),(255,200,50),(230,80,255),(50,230,230),(255,150,70),(160,200,255)]
            gt_uv,gt_depth=project(truth,meta)
            tracks=[('native bank',videos[18],point_predictions[18])]+memory
            projected=[project(points,meta) for _,_,points in tracks]
            def state_frames():
                for frame in range(96):
                    tiles=[_tile(clean[frame],f'GT clean / f{frame}','Rings: fixed physical IDs')]
                    for index,(method,images,points) in enumerate(tracks):
                        image=images[frame].copy()
                        if frame>=32:
                            uv,depth=projected[index];t=frame-32
                            for point,color in enumerate(palette):
                                for xy,radius,thickness in [(gt_uv[t,point],3,1),(uv[t,point],2,-1)]:
                                    if np.isfinite(xy).all() and np.max(np.abs(xy))<1024:cv2.circle(image,tuple(np.rint(xy).astype(int)),radius,color,thickness)
                        tiles.append(_tile(image,f'{method} L18 / f{frame}','Ring=GT, dot=pred; no vis gating'))
                    legend=np.full((304,256,3),22,np.uint8)
                    for index,line in enumerate(['GT after31 is reference only','XYZ projected using fixed camera','Point colors keep original IDs','No matching/alignment to GT','This is one example, one seed','Some E6 cohorts still incomplete']):
                        cv2.putText(legend,line,(4,30+index*36),cv2.FONT_HERSHEY_SIMPLEX,.34,(240,240,240),1,cv2.LINE_AA)
                    tiles.append(legend)
                    yield np.concatenate([np.concatenate(tiles[:3],axis=1),np.concatenate(tiles[3:],axis=1)],axis=0)
            case['videos'].append(_h264(output/f'{kind}_state_readouts_L18.mp4',state_frames(),ffmpeg))
        _explanation_figures(kind,output,clean,videos,errors,truth,gt31,meta['scale_m'])
        for suffix in ['frames','errors']:
            path=output/f'{kind}_{suffix}.png';case['figures'].append(dict(path=path.name,sha256=sha256(path)))
        report['cases'].append(case);write_json(output/'manifest.json',report)
        print('EXPLANATORY MEDIA',kind,'source',source['seed'],'videos',len(case['videos']),flush=True)
    report['status']='completed';report['scope']='Cached formal forecasts only; no new model fitting or future-GT initialization. H264 previews are lossy and never used for quantitative metrics. One predetermined source/kind, not a method ranking.'
    write_json(output/'manifest.json',report)


def _explanation_figures(kind,output,clean,videos,errors,truth,gt31,scale):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    frames=[31,40,49,50,71,72];fig,axes=plt.subplots(4,6,figsize=(12,8))
    for row,(name,images) in enumerate([('GT clean',clean)]+[(f'WM L{length}',videos[length]) for length in [0,18,40]]):
        for col,frame in enumerate(frames):
            axes[row,col].imshow(images[frame]);axes[row,col].set_xticks([]);axes[row,col].set_yticks([])
            if row==0:axes[row,col].set_title(f'Source frame {frame}',fontsize=9)
            if col==0:axes[row,col].set_ylabel(name,fontsize=10)
    fig.suptitle(f'{kind}: same source/checkpoint, different occluder schedules; GT after31 is reference only',fontsize=11)
    fig.tight_layout();fig.savefig(output/f'{kind}_frames.png',dpi=140);plt.close(fig)
    oracle=np.minimum(np.linalg.norm(truth-gt31,axis=-1)/scale,1).mean(1)
    fig,axes=plt.subplots(1,4,figsize=(15,3.7),sharey=True);timeline=np.arange(32,96)
    for ax,length in zip(axes[:3],[0,18,40]):
        ax.plot(timeline,errors[f'native_bank_L{length}'],label='Native bank probe')
        ax.plot(timeline,oracle,'--',color='gray',label='GT31 held fixed (oracle)')
        if length:ax.axvspan(32,32+length-.5,color='gray',alpha=.18)
        ax.set_title(f'Native L{length}');ax.set_xlabel('Source frame');ax.grid(alpha=.2)
    ax=axes[3]
    for name,color in [('native_bank_L18','tab:blue'),('ff_L18','tab:orange'),('gru_L18','tab:green'),('slots_L18','tab:red')]:
        if name in errors:ax.plot(timeline,errors[name],label=name,color=color)
    ax.axvspan(32,49.5,color='gray',alpha=.18);ax.set_title('L18 state readouts');ax.set_xlabel('Source frame');ax.grid(alpha=.2)
    axes[0].set_ylabel('Clipped 3D EPE / fixed object scale')
    for ax in axes:ax.legend(fontsize=6);ax.set_ylim(bottom=0)
    fig.suptitle('Eight fixed IDs; GT31 oracle is evaluator-only. Single-case curves do not establish method superiority.',fontsize=10)
    fig.tight_layout();fig.savefig(output/f'{kind}_errors.png',dpi=160);plt.close(fig)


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
