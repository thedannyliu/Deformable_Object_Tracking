"""Pinned secondary released-task checks; image diagnostics only, no physical GT."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import gc
import cv2,h5py,numpy as np,torch
from omegaconf import OmegaConf
from .acquire import MODEL_REVISION,DATA_REVISION,download
from .core import ROOT,read_json,write_json,sha256,code_version,specification_hash
from .data import URDFKinematics,official_action_function
from .iws import IWSAdapter,random_stream,model_identity

SECONDARY={'bimanual_rope_cam1':('bimanual_rope','bimanual_rope'),
           'single_grasp_cam0':('single_grasp','single_grasp'),
           'bimanual_sweep_cam0':('bimanual_sweep','bimanual_sweep')}


def acquire_transfer(output):
    items=[]
    for model,(task,mode) in SECONDARY.items():
        for suffix in ['checkpoints/best.ckpt','.hydra/config.yaml']:
            items.append(dict(url=f'https://huggingface.co/yixuan1999/interactive-world-sim-checkpoints/resolve/{MODEL_REVISION}/{model}/{suffix}',
                              destination=f'checkpoints/iws/{model}/{suffix}',revision=MODEL_REVISION))
        if task!='bimanual_rope':
            for episode in range(5):
                items.append(dict(url=f'https://huggingface.co/datasets/yixuan1999/interactive-world-sim-min-data/resolve/{DATA_REVISION}/{task}/val/episode_{episode}.hdf5',
                                  destination=f'data/world_memory/iws_real/{task}/val/episode_{episode}.hdf5',revision=DATA_REVISION))
    write_json(Path(output)/'acquisition.json',dict(status='running',planned=items))
    with ThreadPoolExecutor(max_workers=2) as pool:records=list(pool.map(download,items))
    write_json(Path(output)/'acquisition.json',dict(status='completed',records=records))


def _episode(model,episode):
    task,mode=SECONDARY[model];root=ROOT/f'checkpoints/iws/{model}'
    cfg=OmegaConf.load(root/'.hydra/config.yaml');camera=list(cfg.algorithm.obs_keys)[0]
    path=ROOT/f'data/world_memory/iws_real/{task}/val/episode_{episode}.hdf5'
    convert=official_action_function();kin=URDFKinematics(ROOT/'data/world_memory/assets/vx300s.urdf')
    from interactive_world_sim.utils.aloha_conts import MASTER_GRIPPER_JOINT_UNNORMALIZE_FN,PUPPET_GRIPPER_JOINT_NORMALIZE_FN
    with h5py.File(path) as data:
        rgb=data[f'obs/images/{camera}'][:96];joints=data['obs/joint_pos'][:96];bases=data['obs/world_t_robot_base'][:96]
        conditioning=[]
        for joint,base in zip(joints,bases):
            joint=joint.astype(float).copy()
            for robot in range(len(joint)//7):joint[robot*7+6]=MASTER_GRIPPER_JOINT_UNNORMALIZE_FN(PUPPET_GRIPPER_JOINT_NORMALIZE_FN(joint[robot*7+6]))
            conditioning.append(convert(joint,mode,base,kin)[0])
    assert len(rgb)==96
    height,width=rgb.shape[1:3];side=min(height,width);y=(height-side)//2;x=(width-side)//2
    images=np.stack([cv2.resize(image[y:y+side,x:x+side],(128,128),interpolation=cv2.INTER_AREA) for image in rgb])
    return images,np.asarray(conditioning,np.float32),dict(task=task,episode=episode,camera=camera,source_group=f'iws_mini_val/{task}/{episode}',
           source_sha256=sha256(path),source_path=str(path),action_mode=mode,conditioning='measured robot FK, official unchanged conversion; not raw action-command deployment')


def run_transfer(model,output):
    assert model in SECONDARY
    root=ROOT/f'checkpoints/iws/{model}';adapter=IWSAdapter(model,checkpoint=root/'checkpoints/best.ckpt',config=root/'.hydra/config.yaml')
    output=Path(output)/model;output.mkdir(parents=True,exist_ok=True);rows=[]
    version=code_version()
    for episode in range(5):
        rgb,actions,source=_episode(model,episode)
        assert actions.ndim==2 and actions.shape[-1]==int(adapter.metadata['effective_algorithm']['action_dim'])
        for seed in [0,1,2]:
            first={}
            for condition,history,online,length in [('native_h1',1,False,0),('native_h9',9,False,0),('online_clean_h9',9,True,0),('online_mask18_h9',9,True,18)]:
                target=output/f'episode{episode}'/f'seed{seed}'/condition
                signature=specification_hash(dict(source_sha256=source['source_sha256'],model=model_identity(adapter.metadata),
                            code=version,seed=seed,condition=condition,history=history,length=length,online=online))
                if (target/'completion.json').exists():
                    completed=read_json(target/'completion.json');assert all(sha256(target/n)==v for n,v in completed['artifacts'].items())
                    assert completed.get('inputs_signature')==signature,'Changed task/camera inputs; use a new attempt root'
                    rows.append(read_json(target/'run.json')['score']);continue
                target.mkdir(parents=True,exist_ok=False);counts=dict(adapter.counts)
                bank=torch.stack([adapter.encode(image)[0] for image in rgb[32-history:32]])[None];predictions=[]
                for frame in range(32,96):
                    conditioning=actions[frame-history:frame+1]
                    z=adapter.step(bank,conditioning,seed,frame)
                    if frame==32 and condition=='native_h9':
                        with random_stream(seed,frame,'dynamics'):direct=adapter.model.dynamics_forward(bank.clone(),adapter.normalized_actions(conditioning).clone())
                        assert torch.equal(z,direct),'Secondary native forward parity failed'
                    if frame==32 and online:
                        if first:assert np.array_equal(first['online'],z.cpu().numpy())
                        else:first['online']=z.cpu().numpy()
                    predictions.append(np.clip(adapter.decode(z[:,0],seed,frame)*255,0,255).astype(np.uint8))
                    if online:
                        observation=rgb[frame].copy()
                        if 32<=frame<32+length:observation[32:96,32:96]=127
                        z=adapter.encode(observation)[:,None]
                    bank=torch.cat([bank,z],1)[:,-history:]
                predictions=np.asarray(predictions);np.savez_compressed(target/'predictions.npz',rgb=predictions,source_frame_ids=np.arange(32,96))
                error=((predictions.astype(float)-rgb[32:96])/255)**2
                row=dict(model=model,source_group=source['source_group'],episode=episode,seed=seed,condition=condition,
                         rgb_mse=float(error.mean()),first_reveal50_54_mse=float(error[18:23].mean()),
                         first_reveal50_64_mse=float(error[18:33].mean()))
                rows.append(row)
                write_json(target/'run.json',dict(score=row,source=source,model=adapter.metadata,code=code_version(),
                           operation_counts={k:adapter.counts[k]-counts.get(k,0) for k in adapter.counts},
                           temporal_access='RGB through31 then native prediction; online arms inject current real RGB only after predicting that frame',
                           scope='Development-only RGB stress/transfer; no material-point3D GT; camera1 shares source identity with camera0'))
                write_json(target/'completion.json',dict(status='completed',inputs_signature=signature,artifacts={n:sha256(target/n) for n in ['predictions.npz','run.json']}))
        print('TRANSFER',model,episode,flush=True)
    write_json(output/'report.json',dict(status='completed',model=model,physical_sources=5,sampling_seeds=3,cases=60,rows=rows,code=code_version()))
