"""Autoencoder calibration on simulation validation sources, without test access."""
from pathlib import Path

import cv2
import numpy as np
import torch

from .core import code_version,read_json,sha256,write_json
from .iws import IWSAdapter


def color_mask(image,kind):
    r,g,b=np.moveaxis(np.asarray(image),-1,0)
    return ((r-g>.12)&(b-g>.12)) if kind=='rigid' else ((b-r>.10)&(b-g>.08))


def _centroid(mask):
    points=np.argwhere(mask)
    return points.mean(0) if len(points) else None


def ae_check(manifest_path,output,checkpoint=None,source_limit=4):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    manifest=read_json(manifest_path)
    adapter=IWSAdapter('bimanual_rope')
    if checkpoint:
        state=torch.load(checkpoint,map_location='cpu',weights_only=False)['state_dict']
        for name in ['encoder','decoder']:
            prefix=name+'.'
            weights={k[len(prefix):]:v for k,v in state.items() if k.startswith(prefix)}
            getattr(adapter.model,name).load_state_dict(weights,strict=True)
    rows=[];gallery=[]
    kinds=sorted({s['kind'] for s in manifest['sources']})
    for kind in kinds:
        sources=[s for s in manifest['sources'] if s['split']=='val' and s['kind']==kind][:source_limit]
        if len(sources)!=source_limit:raise ValueError('Validation subset incomplete')
        for source in sources:
            with np.load(Path(source['output'])/'episode.npz') as data:
                frames=data['rgb_clean'][[0,31,50,95]]
                masks=data['object_mask'][[0,31,50,95]]
            panes=[]
            for index,(actual,mask) in enumerate(zip(frames,masks)):
                z=adapter.encode(actual)
                predicted=adapter.decode(z,0,index)
                predicted_mask=color_mask(predicted,kind)
                reference_mask=color_mask(actual.astype(float)/255,kind)
                union=np.count_nonzero(predicted_mask|mask)
                iou=np.count_nonzero(predicted_mask&mask)/union if union else 1.
                reference_union=np.count_nonzero(reference_mask|mask)
                reference_iou=np.count_nonzero(reference_mask&mask)/reference_union if reference_union else 1.
                center=_centroid(mask);estimate=_centroid(predicted_mask)
                error=float(np.linalg.norm(center-estimate)/128) if center is not None and estimate is not None else 1.
                squared=(predicted-actual/255.)**2
                rows.append(dict(kind=kind,source=source['output'],frame=[0,31,50,95][index],
                                 mse=float(squared.mean()),foreground_mse=float(squared[mask].mean()) if mask.any() else None,
                                 color_readout_iou=float(iou),reference_color_readout_iou=float(reference_iou),
                                 centroid_error_normalized=error,predicted_presence=bool(predicted_mask.any()),
                                 object_pixels=int(mask.sum())))
                if len(gallery)<8 and index==0:
                    pane=np.concatenate([actual,np.clip(predicted*255,0,255).astype(np.uint8)],axis=1)
                    cv2.putText(pane,f'{kind} seed{source["seed"]}: GT | AE',(2,12),cv2.FONT_HERSHEY_SIMPLEX,.28,(255,255,255),1)
                    gallery.append(pane)
    summary={}
    for kind in kinds:
        values=[r for r in rows if r['kind']==kind]
        summary[kind]={key:float(np.mean([r[key] for r in values])) for key in ['mse','color_readout_iou','reference_color_readout_iou','centroid_error_normalized']}
    write_json(output/'report.json',dict(status='calibration_measured',checkpoint_sha256=sha256(checkpoint) if checkpoint else None,
                initialization='released_rope_ae' if not checkpoint else str(checkpoint),validation_sources_per_kind=source_limit,
                summary=summary,rows=rows,operation_counts=dict(adapter.counts),code=code_version(),
                scope='Observed-image reconstruction and color readout calibration, not dynamics or hidden-state evidence'))
    cv2.imwrite(str(output/'gallery.jpg'),cv2.cvtColor(np.concatenate(gallery,axis=0),cv2.COLOR_RGB2BGR))
    print(summary,flush=True)
