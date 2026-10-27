"""MuJoCo rigid/cable benchmark with fixed material surfaces and physics GT."""
from __future__ import annotations

import hashlib
import os
from pathlib import Path

import cv2
import numpy as np

from .core import ROOT, read_json, sha256, specification_hash, write_json


def scene_xml(kind, center, yaw):
    if kind not in ('rigid','rope'):
        raise ValueError('Unknown physical object')
    x,y=center
    tool_shape='type="cylinder" size=".028 .10"' if kind=='rigid' else 'type="sphere" size=".028"'
    tool_z=.10 if kind=='rigid' else .04
    if kind=='rigid':
        target=f'''<body name="target" pos="{x} {y} .021" euler="0 0 {yaw}">
          <joint name="target_x" type="slide" axis="1 0 0"/>
          <joint name="target_y" type="slide" axis="0 1 0"/>
          <joint name="target_yaw" type="hinge" axis="0 0 1" damping=".002"/>
          <geom name="stem" type="box" size=".04 .13 .02" rgba=".65 .24 .65 1" mass=".12"/>
          <geom name="cap" type="box" pos="0 .10 0" size=".13 .04 .02" rgba=".65 .24 .65 1" mass=".08"/>
        </body>'''
    else:
        target=f'''<composite prefix="rope" type="cable" curve="s" count="25 1 1" size=".6" offset="{x-.3} {y} .045" initial="free">
          <plugin plugin="mujoco.elasticity.cable"><config key="twist" value="1e5"/><config key="bend" value="2e5"/><config key="vmax" value="0"/></plugin>
          <joint kind="main" damping=".002"/><geom type="capsule" size=".009" rgba=".12 .35 .7 1" density="1000"/>
        </composite>'''
    return f'''<mujoco model="world_memory_{kind}">
      <compiler angle="radian"/><option timestep=".005" integrator="implicitfast"/>
      <extension><plugin plugin="mujoco.elasticity.cable"/></extension>
      <visual><global offwidth="128" offheight="128"/><quality shadowsize="512"/></visual>
      <default><geom friction=".005 .001 .0001" solref=".01 1"/></default>
      <worldbody>
        <light pos="0 0 2" dir="0 0 -1" diffuse=".8 .8 .8" ambient=".35 .35 .35" castshadow="false"/>
        <camera name="view" pos="0 -.65 1.3" xyaxes="1 0 0 0 .894427 .447214" fovy="45"/>
        <geom name="table" type="plane" size="1 1 .1" rgba=".78 .76 .72 1"/>
        <geom name="wall_left" type="box" pos="-.48 0 .05" size=".02 .5 .05" rgba=".5 .5 .5 1"/>
        <geom name="wall_right" type="box" pos=".48 0 .05" size=".02 .5 .05" rgba=".5 .5 .5 1"/>
        <geom name="wall_back" type="box" pos="0 .48 .05" size=".5 .02 .05" rgba=".5 .5 .5 1"/>
        <geom name="wall_front" type="box" pos="0 -.48 .05" size=".5 .02 .05" rgba=".5 .5 .5 1"/>
        <body name="left_pusher" mocap="true" pos="-.5 -.4 {tool_z}"><geom name="left_tool" {tool_shape} rgba=".85 .35 .12 1"/></body>
        <body name="right_pusher" mocap="true" pos=".5 -.4 {tool_z}"><geom name="right_tool" {tool_shape} rgba=".85 .35 .12 1"/></body>
        {target}
      </worldbody>
    </mujoco>'''


def tool_command(kind,regime,nominal,frame):
    z=.10 if kind=='rigid' else (.035 if regime=='contact' else .04)
    if regime=='contact':
        y=nominal[1]-.30+(.40 if kind=='rigid' else .60)*min(frame/60,1)
        return np.array([[nominal[0]-.10,y,z],[nominal[0]+.10,y,z]])
    return np.array([[-.5,-.4,z],[.5,-.4,z]])


def apply_motion_impulse(model,data,kind,velocity):
    import mujoco
    if kind=='rigid':
        # Slide axes rotate with the initial body yaw; convert world XY velocity.
        body=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_BODY,'target')
        rotation=data.xmat[body].reshape(3,3)
        local=rotation.T@np.r_[velocity,0.]
        for index,name in enumerate(['target_x','target_y']):
            joint=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_JOINT,name)
            data.qvel[model.jnt_dofadr[joint]]=local[index]
    else:
        free=[j for j in range(model.njnt) if model.jnt_type[j]==mujoco.mjtJoint.mjJNT_FREE]
        if len(free)!=1:raise ValueError('Expected one root free joint')
        address=model.jnt_dofadr[free[0]];data.qvel[address:address+2]=velocity


def _project(model,data,points,width=128,height=128):
    camera=0
    local=(points-data.cam_xpos[camera])@data.cam_xmat[camera].reshape(3,3)
    depth=-local[:,2]
    focal=.5*height/np.tan(np.deg2rad(model.cam_fovy[camera])*.5)
    uv=np.stack([focal*local[:,0]/depth+(width-1)/2,
                 -focal*local[:,1]/depth+(height-1)/2],axis=-1)
    return uv,depth


def _material_points(model,data,kind,target_geoms):
    if kind=='rigid':
        geom_ids=np.array([target_geoms[0]]*4+[target_geoms[1]]*4)
        offsets=np.array([[x,y,.02] for x in [-.03,.03] for y in [-.11,.015]]+
                         [[x,y,.02] for x in [-.11,.11] for y in [-.025,.025]])
    else:
        geom_ids=np.array(target_geoms)[np.linspace(0,len(target_geoms)-1,8).round().astype(int)]
        offsets=[]
        for geom in geom_ids:
            direction=data.cam_xpos[0]-data.geom_xpos[geom]
            local=direction@data.geom_xmat[geom].reshape(3,3)
            local[2]=0
            offsets.append(local/np.linalg.norm(local)*model.geom_size[geom,0])
        offsets=np.asarray(offsets)
    return geom_ids,offsets


def generate(kind,regime,seed,output,*,variant=0,frames=200,save_video=False):
    os.environ.setdefault('MUJOCO_GL','egl')
    import mujoco
    if regime not in ('static','moving','contact'):
        raise ValueError('Unknown motion regime')
    output=Path(output)
    if output.exists():
        raise ValueError('Immutable source output already exists')
    rng=np.random.default_rng(seed)
    nominal=rng.uniform([-.04,-.04],[.04,.04])
    center=nominal.copy();center[0]+=(-.055 if variant==1 else .055 if variant==2 else 0)
    yaw=rng.uniform(-.35,.35)
    xml=scene_xml(kind,center,yaw)
    model=mujoco.MjModel.from_xml_string(xml)
    data=mujoco.MjData(model)
    renderer=mujoco.Renderer(model,128,128)
    target_geoms=[i for i in range(model.ngeom) if (mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_GEOM,i) or '').startswith('rope')]
    if kind=='rigid':
        target_geoms=[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,n) for n in ['stem','cap']]
    tool_geoms=[mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,n) for n in ['left_tool','right_tool']]
    if not target_geoms:
        raise ValueError('Missing object geometry')
    for _ in range(100):
        mujoco.mj_step(model,data)
    geom_ids,offsets=_material_points(model,data,kind,target_geoms)
    rgb=[];positions=[];uvs=[];visible=[];known=[];masks=[];qpos=[];qvel=[];actions=[];contacts=[];poses=[]
    initial_velocity=rng.uniform([.10,-.03],[.14,.03])
    for frame in range(frames):
        tool=tool_command(kind,regime,nominal,frame)
        data.mocap_pos[:]=tool
        if frame==20 and regime=='moving':
            apply_motion_impulse(model,data,kind,initial_velocity)
        action_contact_count=0
        for _ in range(20):
            mujoco.mj_step(model,data)
            action_contact_count+=sum((int(c.geom1) in target_geoms and int(c.geom2) in tool_geoms) or
                                      (int(c.geom2) in target_geoms and int(c.geom1) in tool_geoms) for c in data.contact)
        if not np.isfinite(data.qpos).all() or not np.isfinite(data.qvel).all():
            raise RuntimeError('Non-finite physics state')
        rotations=data.geom_xmat[geom_ids].reshape(-1,3,3)
        points=data.geom_xpos[geom_ids]+np.einsum('nij,nj->ni',rotations,offsets)
        uv,depth=_project(model,data,points)
        renderer.update_scene(data,camera='view')
        image=renderer.render().copy()
        renderer.enable_depth_rendering();renderer.update_scene(data,camera='view');depth_image=renderer.render().copy();renderer.disable_depth_rendering()
        renderer.enable_segmentation_rendering();renderer.update_scene(data,camera='view');segmentation=renderer.render().copy();renderer.disable_segmentation_rendering()
        objmask=np.isin(segmentation[:,:,0],target_geoms)&(segmentation[:,:,1]==mujoco.mjtObj.mjOBJ_GEOM)
        inside=(uv[:,0]>=0)&(uv[:,0]<128)&(uv[:,1]>=0)&(uv[:,1]<128)&(depth>0)
        pixel=np.clip(np.rint(uv).astype(int),0,127)
        difference=np.abs(depth_image[pixel[:,1],pixel[:,0]]-depth)
        vis=inside&(difference<.006)
        certainty=(~inside)|(difference<.003)|(difference>.012)
        rgb.append(image);positions.append(points.copy());uvs.append(uv);visible.append(vis);known.append(certainty)
        masks.append(objmask);qpos.append(data.qpos.copy());qvel.append(data.qvel.copy());actions.append(tool.reshape(-1))
        contacts.append(action_contact_count)
        if kind=='rigid':
            body=mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_BODY,'target')
            poses.append(np.r_[data.xpos[body],data.xquat[body]])
    renderer.close()
    rgb=np.asarray(rgb);positions=np.asarray(positions);qpos=np.asarray(qpos);qvel=np.asarray(qvel)
    output.mkdir(parents=True)
    (output/'scene.xml').write_text(xml)
    np.savez_compressed(output/'episode.npz',rgb_clean=rgb,material_positions_3d=positions,
                        projected_points_2d=np.asarray(uvs),point_visible_clean=np.asarray(visible),
                        visibility_known=np.asarray(known),object_mask=np.asarray(masks),
                        qpos=qpos,qvel=qvel,robot_actions=np.asarray(actions),contact_count=np.asarray(contacts),
                        rigid_pose=np.asarray(poses),material_geom_ids=geom_ids,material_local_offsets=offsets,
                        source_frame_ids=np.arange(frames),timestamps=np.arange(1,frames+1)*.1)
    scale=.6 if kind=='rope' else .36
    displacement=np.linalg.norm(positions-positions[:1],axis=-1).mean(axis=-1)
    metadata=dict(protocol='mujoco-material-memory-v3-planar-rigid' if kind=='rigid' else 'mujoco-material-memory-v1',kind=kind,regime_intended=regime,physical_seed=seed,variant=variant,
                  source_group=f'{kind}/{regime}/seed{seed}',frames=frames,mujoco_version=mujoco.__version__,
                  physics_timestep=.005,substeps_per_action=20,action_seconds=.1,render_wh=[128,128],
                  material_identity='fixed geometry ID and fixed local surface coordinate; no per-frame reassignment',
                  point_ids=[f'{kind}/geom{g}/surface{i}' for i,g in enumerate(geom_ids)],scale_m=scale,
                  camera_position=data.cam_xpos[0].tolist(),camera_rotation=data.cam_xmat[0].tolist(),
                  camera_fovy=float(model.cam_fovy[0]),pixel_convention='integer-center; principal point63.5,63.5',
                  visibility='renderer depth surface-point check; ambiguous residual band excluded',
                  shadow_enabled=False,robot_action_kind='two commanded kinematic pusher XYZ positions',
                  reference_access='evaluator only; inference obtains selected RGB and robot actions',
                  motion_from_first_max_m=float(displacement.max()),
                  hidden_window_displacement_m=float(np.linalg.norm(positions[50]-positions[31],axis=-1).mean()),
                  contact_steps_32_72=int(np.count_nonzero(contacts[32:72])),
                  initial_visible=int(np.sum(visible[0])),
                  physics_state_sha256=hashlib.sha256(qpos.tobytes()+qvel.tobytes()).hexdigest(),
                  scene_sha256=sha256(output/'scene.xml'),episode_sha256=sha256(output/'episode.npz'),
                  generator_sha256=sha256(__file__))
    write_json(output/'metadata.json',metadata)
    if save_video:
        writer=cv2.VideoWriter(str(output/'clean.mp4'),cv2.VideoWriter_fourcc(*'mp4v'),10,(128,128))
        for image in rgb:writer.write(cv2.cvtColor(image,cv2.COLOR_RGB2BGR))
        writer.release()
    print(f"SIM {kind} {regime} seed={seed} motion={metadata['motion_from_first_max_m']:.3f} contacts={metadata['contact_steps_32_72']}",flush=True)
    return metadata


def pilot(output):
    output=Path(output)
    output.mkdir(parents=True,exist_ok=False)
    results=[]
    for kind in ['rigid','rope']:
        for regime in ['static','moving','contact']:
            for seed in [0,1]:
                results.append(generate(kind,regime,seed,output/kind/regime/f'seed{seed}',save_video=True))
    write_json(output/'pilot.json',dict(status='generated_not_yet_audited',sources=results))


def dataset_plan(config_path,output):
    output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False)
    config=read_json(config_path)
    if config.get('retired_reason'):raise ValueError(f'Historical configuration: {config["retired_reason"]}; use its original frozen package')
    sources=[]
    for split,setting in config['splits'].items():
        for kind in config['kinds']:
            for index in range(setting['sources_per_kind']):
                regime=config['regimes'][index%len(config['regimes'])]
                seed=setting['seed_start']+index
                sources.append(dict(split=split,kind=kind,regime=regime,seed=seed,
                                    output=str(output/split/kind/regime/f'seed{seed}')))
    manifest=dict(config=config,sources=sources,generator_sha256=sha256(__file__))
    write_json(output/'manifest.json',manifest)
    print(f'PLANNED {len(sources)} physical sources',flush=True)


def dataset_generate(manifest_path,kind,shard=0,shards=1):
    manifest=read_json(manifest_path)
    if manifest['generator_sha256']!=sha256(__file__):raise ValueError('Generator changed')
    sources=[s for s in manifest['sources'] if s['kind']==kind and s['seed']%shards==shard]
    sources.sort(key=lambda s:(0 if s['split']=='val' and s['seed']<10012 else
                              1 if s['split']=='train' and s['seed']<64 else 2,
                              ['train','val','test'].index(s['split']),s['seed']))
    completed=[]
    for source in sources:
        output=Path(source['output'])
        if (output/'metadata.json').exists():
            old=read_json(output/'metadata.json')
            if old['generator_sha256']!=manifest['generator_sha256'] or old['episode_sha256']!=sha256(output/'episode.npz'):
                raise ValueError('Cached physics source changed')
        else:
            generate(kind,source['regime'],source['seed'],output,frames=manifest['config']['frames'])
        completed.append(source['output'])
        write_json(Path(manifest_path).parent/f'worker_{kind}_{shard}of{shards}.json',
                   dict(status='running',planned=len(sources),completed=completed))
    write_json(Path(manifest_path).parent/f'worker_{kind}_{shard}of{shards}.json',
               dict(status='completed',planned=len(sources),completed=completed))
