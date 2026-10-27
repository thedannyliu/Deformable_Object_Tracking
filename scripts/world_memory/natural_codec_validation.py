"""All-source privileged codec validation on disjoint natural scene RGB."""
from __future__ import annotations
import argparse
import os
from pathlib import Path
import numpy as np
from .core import ROOT,read_json,write_json,sha256,code_version,runtime


def mask_scores(target,estimate,minimum_pixels):
    area=target.sum((1,2));union=(target|estimate).sum((1,2));intersection=(target&estimate).sum((1,2))
    iou=np.divide(intersection,union,out=np.full(len(area),np.nan),where=union>0)
    eligible=area>=minimum_pixels;absent=area==0;predicted=estimate.sum((1,2))
    return dict(target_pixels=area.tolist(),predicted_pixels=predicted.tolist(),eligible=eligible.tolist(),
                iou=[float(v) if np.isfinite(v) else None for v in iou],
                mean_iou=float(iou[eligible].mean()) if eligible.any() else None,
                eligible_frames=int(eligible.sum()),absent_frames=int(absent.sum()),
                absent_false_positive_pixels=float(predicted[absent].mean()) if absent.any() else None)


def validate(config_path,output,ffmpeg):
    os.environ.setdefault('MUJOCO_GL','egl')
    import mujoco
    from .iws import IWSAdapter
    from .sim_evaluate import color_mask
    from .foundation import tool_color
    from .visual_review import _h264,_tile
    config=read_json(config_path);settings=config['evaluation'];manifest=read_json(ROOT/config['dataset_manifest'])
    assert manifest['status']=='completed_codec_dataset'
    sources=[s for s in manifest['sources'] if s['split']==settings['split']]
    assert len(sources)==settings['sources'] and sorted(s['seed'] for s in sources)==list(range(settings['seed_start'],settings['seed_start']+settings['sources']))
    training_root=ROOT/config['training_output'];status=read_json(training_root/'status.json');spec=read_json(training_root/'specification.json')
    assert status['status']=='completed' and status['steps']==config['training']['steps'] and status['frozen_encoder_exact_verified']
    assert spec['decoder_only'] and spec['initialization']['sha256']==config['baseline_checkpoint_sha256']
    baseline=ROOT/config['baseline_checkpoint'];adapted=training_root/'final.ckpt'
    assert sha256(baseline)==config['baseline_checkpoint_sha256'] and sha256(adapted)==status['checkpoint_sha256']
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    report=dict(status='running',config=config,config_sha256=sha256(config_path),dataset_manifest_sha256=sha256(ROOT/config['dataset_manifest']),
                models={},sources=[],scope=config['scope'],code=code_version(),**runtime());write_json(output/'report.json',report)
    import torch
    initial_state=torch.load(baseline,map_location='cpu',weights_only=False)['state_dict']
    final_state=torch.load(adapted,map_location='cpu',weights_only=False)['state_dict']
    encoder_keys=[k for k in initial_state if k.startswith('encoder.')]
    assert encoder_keys and set(encoder_keys)=={k for k in final_state if k.startswith('encoder.')}
    assert all(torch.equal(initial_state[k],final_state[k]) for k in encoder_keys)
    changed_decoder=sum(not torch.equal(initial_state[k],final_state[k]) for k in initial_state if k.startswith('decoder.'))
    assert changed_decoder>0
    report['checkpoint_transfer_proof']=dict(exact_encoder_state_tensors=len(encoder_keys),changed_decoder_state_tensors=changed_decoder)
    del initial_state,final_state
    ground_truth=[]
    for source in sources:
        folder=Path(source['output']);meta=read_json(folder/'metadata.json');assert sha256(folder/'episode.npz')==meta['episode_sha256']
        with np.load(folder/'episode.npz') as data:
            assert set(data.files)=={'rgb_observed','robot_actions','source_frame_ids','timestamps'}
            observed=data['rgb_observed'].copy();controls=data['robot_actions'].copy();frame_ids=data['source_frame_ids'].copy()
        physical=Path(meta['source_trajectory']);assert sha256(physical)==meta['source_trajectory_sha256']
        assert sha256(physical.parent/'scene.xml')==meta['source_scene_sha256']
        with np.load(physical) as data:state={k:data[k].copy() for k in data.files}
        assert np.array_equal(controls,state['actions']) and np.array_equal(frame_ids,state['source_frame_ids'])
        model=mujoco.MjModel.from_xml_path(str(physical.parent/'scene.xml'));data=mujoco.MjData(model)
        object_ids=[g for g in range(model.ngeom) if (mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_GEOM,g) or '').startswith('rope')]
        tool_ids=[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,name) for name in ['left_tool','right_tool']]
        masks=[]
        with mujoco.Renderer(model,128,128) as renderer:
            option=mujoco.MjvOption();option.geomgroup[5]=1
            for t in range(len(observed)):
                data.qpos[:]=state['qpos'][t];data.qvel[:]=state['qvel'][t];data.mocap_pos[:]=controls[t].reshape(2,3);mujoco.mj_forward(model,data)
                renderer.update_scene(data,camera='view',scene_option=option);rgb=renderer.render().copy()
                assert np.array_equal(rgb,observed[t]),'Validation state replay changed actual RGB input'
                renderer.enable_segmentation_rendering();renderer.update_scene(data,camera='view',scene_option=option);seg=renderer.render().copy();renderer.disable_segmentation_rendering()
                native=seg[:,:,1]==mujoco.mjtObj.mjOBJ_GEOM
                masks.append([native&np.isin(seg[:,:,0],object_ids),native&np.isin(seg[:,:,0],tool_ids)])
        target=output/f"seed{source['seed']}";target.mkdir()
        masks=np.asarray(masks);np.savez_compressed(target/'reference.npz',object_mask=masks[:,0],tool_mask=masks[:,1],source_frame_ids=frame_ids)
        ground_truth.append((source,observed,masks,frame_ids,target))
    for label,checkpoint in [('baseline',baseline),('decoder_only',adapted)]:
        adapter=IWSAdapter('sim_rope_clean',checkpoint=checkpoint);report['models'][label]=adapter.metadata
        for source,observed,masks,frame_ids,target in ground_truth:
            before=dict(adapter.counts);predicted=[];latents=[]
            for t,image in enumerate(observed):
                z=adapter.encode(image);latents.append(z[0].detach().cpu().numpy())
                predicted.append(np.clip(adapter.decode(z,settings['sampling_seed'],t)*255,0,255).astype(np.uint8))
            predicted=np.asarray(predicted);counts={k:adapter.counts[k]-before.get(k,0) for k in adapter.counts}
            if label=='decoder_only':
                with np.load(target/'baseline/codec.npz') as old:
                    assert np.array_equal(old['current_latents'],np.asarray(latents)), 'Effective encoder coordinates changed'
            assert counts['encoder']==len(observed) and counts['decoder']==3*len(observed) and counts.get('dynamics',0)==0
            scores={name:mask_scores(mask,estimate,settings['minimum_target_pixels']) for name,mask,estimate in
                    [('object',masks[:,0],color_mask(predicted.astype(float)/255,'rope')),('tool',masks[:,1],tool_color(predicted))]}
            destination=target/label;destination.mkdir()
            np.savez_compressed(destination/'codec.npz',reconstruction_rgb=predicted,current_latents=np.asarray(latents),source_frame_ids=frame_ids)
            def frames():
                for t in range(len(observed)):
                    yield np.concatenate([_tile(observed[t],f'Actual board-on / f{t}','Ground-truth current RGB'),_tile(predicted[t],f'{label} AE / f{t}','PRIVILEGED current observation; no dynamics')],axis=1)
            video=_h264(destination/'comparison.mp4',frames(),Path(ffmpeg))
            row=dict(seed=source['seed'],label=label,scores=scores,rgb_mse=float(np.square((predicted.astype(float)-observed)/255).mean()),
                     operation_counts=counts,codec_sha256=sha256(destination/'codec.npz'),reference_sha256=sha256(target/'reference.npz'),
                     source_episode_sha256=sha256(Path(source['output'])/'episode.npz'),path=str(destination),video=video)
            report['sources'].append(row);write_json(destination/'scores.json',row);write_json(output/'report.json',report)
            print('NATURAL VALIDATION',label,source['seed'],{k:v['mean_iou'] for k,v in scores.items()},flush=True)
        for handle in adapter.hooks:handle.remove()
        del adapter
        import gc,torch
        gc.collect();torch.cuda.empty_cache()
    for label in ['baseline','decoder_only']:
        rows=[r for r in report['sources'] if r['label']==label]
        values={name:[r['scores'][name]['mean_iou'] for r in rows] for name in ['object','tool']}
        passed=all(v is not None and v>=settings['minimum_per_source_iou'] for array in values.values() for v in array)
        passed=bool(passed and all(np.mean(v)>=settings['minimum_macro_iou'] for v in values.values()))
        report['models'][label]['validation_gate_passed']=passed
    report['status']='completed_natural_codec_validation';write_json(output/'report.json',report)


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__);p.add_argument('--config',required=True);p.add_argument('--output',required=True);p.add_argument('--ffmpeg',required=True);a=p.parse_args();validate(a.config,a.output,a.ffmpeg)
