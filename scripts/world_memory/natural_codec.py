"""Privileged current-RGB codec diagnostic before natural-scene dynamics fits."""
from pathlib import Path
import numpy as np
from .core import ROOT,read_json,write_json,sha256,code_version,runtime
from .iws import IWSAdapter
from .sim_evaluate import color_mask
from .foundation import tool_color
from .visual_review import _h264,_tile


def check(config_path,output,ffmpeg):
    config=read_json(config_path);output=Path(output);output.mkdir(parents=True,exist_ok=False)
    audit_path=ROOT/config['audit_report'];audited=read_json(audit_path)
    assert audited['status']=='passed_independent_GT_readback'
    checkpoint=ROOT/config['checkpoint'];assert sha256(checkpoint)==config['checkpoint_sha256']
    render_report=read_json(ROOT/config['render_report'])
    assert sha256(ROOT/config['render_report'])==audited['source_report_sha256']
    kind=config['kind'];candidate=audited['selected_candidates'][kind];assert candidate==config['candidate']
    cases=[r for r in render_report['rows'] if r['kind']==kind and r['candidate']==candidate]
    assert [r['seed'] for r in cases]==config['seeds'] and all(r['render_gate_passed'] for r in cases)
    adapter=IWSAdapter(f'sim_{kind}_clean',checkpoint=checkpoint)
    report=dict(status='running',protocol='Privileged reconstruction of current actual board-on RGB, no dynamics or prediction claim',
                config=config,config_sha256=sha256(config_path),audit_sha256=sha256(audit_path),model=adapter.metadata,
                code=code_version(),cases=[],**runtime())
    write_json(output/'report.json',report)
    for case in cases:
        source=Path(case['output']);assert sha256(source/'renders.npz')==case['renders_sha256']
        with np.load(source/'renders.npz') as a:observed=a['rgb_occluded'].copy();mask=a['object_mask_occluded'].copy()
        reconstructed=[];latents=[];before=dict(adapter.counts)
        for frame,image in enumerate(observed):
            z=adapter.encode(image);latents.append(z[0].detach().cpu().numpy())
            reconstructed.append(np.clip(adapter.decode(z,config['sampling_seed'],frame)*255,0,255).astype(np.uint8))
        predicted=np.asarray(reconstructed);latents=np.asarray(latents);tools=tool_color(observed);pred_tools=tool_color(predicted)
        counts={k:adapter.counts[k]-before.get(k,0) for k in adapter.counts}
        assert counts.get('encoder')==160 and counts.get('decoder')==480 and counts.get('dynamics',0)==0 and counts.get('attention',0)==0,counts
        per_frame={};means={}
        for name,target,estimate in [('object',mask,color_mask(predicted.astype(float)/255,kind)),('tool',tools,pred_tools)]:
            area=target.sum((1,2));union=(target|estimate).sum((1,2));overlap=(target&estimate).sum((1,2))
            values=np.divide(overlap,union,out=np.full(160,np.nan),where=union>0)
            eligible=area>=config['minimum_target_pixels'];absent=area==0
            per_frame[name]=dict(target_pixels=area.tolist(),predicted_pixels=estimate.sum((1,2)).tolist(),
                                 iou=[float(v) if np.isfinite(v) else None for v in values],eligible=eligible.tolist())
            means[name]=dict(eligible_frames=int(eligible.sum()),mean_iou=float(values[eligible].mean()) if eligible.any() else None,
                             absent_GT_frames=int(absent.sum()),mean_absent_false_positive_pixels=float(estimate.sum((1,2))[absent].mean()) if absent.any() else None)
        destination=output/f'seed{case["seed"]}';destination.mkdir()
        np.savez_compressed(destination/'codec.npz',observed_rgb=observed,reconstruction_rgb=predicted,current_observation_latents=latents,source_frame_ids=np.arange(160))
        def frames():
            for frame in range(160):
                yield np.concatenate([_tile(observed[frame],f'GT board-on / f{frame}','Actual current RGB'),_tile(predicted[frame],f'AE reconstruction / f{frame}','PRIVILEGED: sees current actual RGB')],axis=1)
        video=_h264(destination/'comparison.mp4',frames(),Path(ffmpeg))
        detail=dict(seed=case['seed'],source=str(source),source_sha256=case['renders_sha256'],point_ids=case['point_ids'],
                    per_frame=per_frame,summary=means,rgb_mse=float((((predicted.astype(float)-observed)/255)**2).mean()),
                    operation_counts=counts,codec_sha256=sha256(destination/'codec.npz'),video=video)
        write_json(destination/'scores.json',detail);report['cases'].append(dict(**detail,path=str(destination)))
        write_json(output/'report.json',report);print('NATURAL CODEC',case['seed'],means,flush=True)
    # Development gate only, fixed before looking at outputs. Undefined never passes.
    per_source=[c['summary'][name]['mean_iou'] for c in report['cases'] for name in ['object','tool']]
    by_type={name:[c['summary'][name]['mean_iou'] for c in report['cases']] for name in ['object','tool']}
    passed=bool(all(v is not None and v>=config['minimum_per_source_iou'] for v in per_source)
                and all(np.mean(values)>=config['minimum_macro_iou'] for values in by_type.values()))
    report.update(status='completed_codec_diagnostic',development_gate_passed=passed)
    write_json(output/'report.json',report)
