"""Same-renderer triangular-sheet extension with exact material-vertex visibility."""
import hashlib
import os
from pathlib import Path
import numpy as np
from .core import read_json,write_json,sha256
from .sim import _project


def cloth_scene(center,regime):
    x,y=center;right=regime!='fold_right';sign=1 if right else -1
    pins='0 8' if right else '72 80';corners=[72,80] if right else [0,8]
    uv=' '.join(f'{i/8} {j/8}' for i in range(9) for j in range(9))
    return f'''<mujoco><compiler angle="radian"/><option timestep=".001" integrator="implicitfast" solver="Newton" iterations="80" jacobian="sparse"/>
    <visual><global offwidth="128" offheight="128"/></visual>
    <asset><texture name="sheettex" type="2d" builtin="checker" width="256" height="256" rgb1=".10 .30 .65" rgb2=".3 .55 .9"/>
    <material name="sheetmat" texture="sheettex" texrepeat="2 2" rgba="1 1 1 1"/></asset>
    <default><geom friction=".15 .005 .001" solref=".02 1"/></default>
    <worldbody><light pos="0 0 2" dir="0 0 -1" diffuse=".8 .8 .8" ambient=".35 .35 .35" castshadow="false"/>
    <camera name="view" pos="0 -.65 1.3" xyaxes="1 0 0 0 .894427 .447214" fovy="45"/>
    <geom name="table" type="plane" size="1 1 .1" rgba=".78 .76 .72 1"/>
    <body name="grip0" mocap="true" pos="{x+sign*.21} {y-.21} .025"><geom type="sphere" size=".012" rgba=".85 .35 .12 1"/></body>
    <body name="grip1" mocap="true" pos="{x+sign*.21} {y+.21} .025"><geom type="sphere" size=".012" rgba=".85 .35 .12 1"/></body>
    <flexcomp name="cloth" type="grid" count="9 9 1" spacing=".0525 .0525 .0525" pos="{x} {y} .025" dim="2" mass=".05" radius=".004" material="sheetmat" texcoord="{uv}">
    <edge equality="true" damping=".01" solref=".02 1"/><contact selfcollide="auto" friction=".15 .005 .001" solref=".02 1"/><pin id="{pins}"/></flexcomp></worldbody>
    <equality><connect body1="cloth_{corners[0]}" body2="grip0" anchor="0 0 0" solref=".02 1"/>
    <connect body1="cloth_{corners[1]}" body2="grip1" anchor="0 0 0" solref=".02 1"/></equality></mujoco>'''


def cloth_command(center,regime,frame,delay):
    x,y=center;phase=np.clip((frame-20-delay)/45,0,1);sign=-1 if regime=='fold_right' else 1
    px=x+sign*(.21-(.37*phase if regime!='lift' else 0))
    z=.025+.25*np.sin(np.pi*phase)
    return np.array([[px,y-.21,z],[px,y+.21,z]])


def _occluded_by_triangles(camera,point,vertices,triangles,point_id):
    distance=np.linalg.norm(point-camera);direction=(point-camera)/distance
    a=vertices[triangles[:,0]];e1=vertices[triangles[:,1]]-a;e2=vertices[triangles[:,2]]-a
    h=np.cross(np.broadcast_to(direction,e2.shape),e2);det=np.einsum('ij,ij->i',e1,h)
    valid=np.abs(det)>1e-10;inverse=np.divide(1,det,out=np.zeros_like(det),where=valid)
    s=camera-a;u=inverse*np.einsum('ij,ij->i',s,h);q=np.cross(s,e1)
    v=inverse*(q@direction);t=inverse*np.einsum('ij,ij->i',e2,q)
    hit=valid&(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)&(t>1e-6)&(t<distance-.0005)
    hit&=~np.any(triangles==point_id,axis=1)
    return bool(hit.any())


def generate_cloth(regime,seed,output,frames=200):
    os.environ.setdefault('MUJOCO_GL','egl')
    import mujoco
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    rng=np.random.default_rng(seed);center=rng.uniform(-.03,.03,2);delay=int(rng.integers(-3,4))
    xml=cloth_scene(center,regime);model=mujoco.MjModel.from_xml_string(xml);data=mujoco.MjData(model)
    (output/'scene.xml').write_text(xml)
    renderer=mujoco.Renderer(model,128,128);mujoco.mj_forward(model,data)
    for _ in range(100):mujoco.mj_step(model,data)
    point_ids=np.array([18,22,26,36,40,54,58,62]);triangles=model.flex_elem.reshape(-1,3).copy()
    arrays={name:[] for name in ['rgb_clean','material_positions_3d','projected_points_2d','point_visible_clean','point_self_occluded_clean','visibility_known','object_mask','qpos','qvel','robot_actions','contact_count']}
    for frame in range(frames):
        command=cloth_command(center,regime,frame,delay);data.mocap_pos[:]=command
        for _ in range(100):mujoco.mj_step(model,data)
        vertices=data.flexvert_xpos.copy();points=vertices[point_ids]
        if not np.isfinite(vertices).all() or np.abs(vertices[:,:2]).max()>.8 or vertices[:,2].max()>.6 or vertices[:,2].min()<-.02:
            write_json(output/'failure.json',dict(seed=seed,regime=regime,frame=frame,reason='physical admissibility'))
            np.savez_compressed(output/'failed_state.npz',qpos=data.qpos.copy(),qvel=data.qvel.copy(),vertices=vertices,command=command)
            renderer.close()
            raise RuntimeError('Invalid sheet physics; no source filtering allowed')
        uv,depth=_project(model,data,points);inside=(uv[:,0]>=0)&(uv[:,0]<128)&(uv[:,1]>=0)&(uv[:,1]<128)&(depth>0)
        vis=[];self_hidden=[]
        for point,index,valid in zip(points,point_ids,inside):
            hidden=_occluded_by_triangles(data.cam_xpos[0],point,vertices,triangles,index)
            self_hidden.append(hidden)
            ray=point-data.cam_xpos[0];distance=np.linalg.norm(ray);geomid=np.zeros(1,np.int32)
            first=mujoco.mj_ray(model,data,data.cam_xpos[0],ray/distance,None,1,-1,geomid)
            hidden|=(first>=0 and first<distance-.0005)
            vis.append(bool(valid and not hidden))
        renderer.update_scene(data,camera='view');image=renderer.render().copy()
        renderer.enable_segmentation_rendering();renderer.update_scene(data,camera='view');seg=renderer.render().copy();renderer.disable_segmentation_rendering()
        mask=(seg[:,:,1]==mujoco.mjtObj.mjOBJ_FLEX)&(seg[:,:,0]==0)
        values=dict(rgb_clean=image,material_positions_3d=points,projected_points_2d=uv,point_visible_clean=np.asarray(vis),point_self_occluded_clean=np.asarray(self_hidden),
                    visibility_known=np.ones(8,bool),object_mask=mask,qpos=data.qpos.copy(),qvel=data.qvel.copy(),robot_actions=command.reshape(-1),contact_count=data.ncon)
        for key,value in values.items():arrays[key].append(value)
    renderer.close();arrays={key:np.asarray(value) for key,value in arrays.items()}
    warnings=[int(w.number) for w in data.warning]
    if any(warnings):
        write_json(output/'failure.json',dict(seed=seed,regime=regime,reason='solver warnings',warnings=warnings));raise RuntimeError('Sheet solver warnings')
    (output/'scene.xml').write_text(xml)
    np.savez_compressed(output/'episode.npz',**arrays,rigid_pose=np.empty((0,)),material_geom_ids=point_ids,material_local_offsets=np.zeros((8,3)),
                        source_frame_ids=np.arange(frames),timestamps=np.arange(1,frames+1)*.1)
    xyz=arrays['material_positions_3d'];q=arrays['qpos'];v=arrays['qvel']
    meta=dict(protocol='mujoco-inextensible-triangular-sheet-v3-noncorner-queries',kind='cloth',regime_intended=regime,physical_seed=seed,source_group=f'cloth/{regime}/seed{seed}',
              frames=frames,mujoco_version=mujoco.__version__,physics_timestep=.001,substeps_per_action=100,scale_m=.6,
              point_ids=[f'cloth/vertex{i}' for i in point_ids],visibility='Exact double-sided mesh ray intersections plus native geometric ray; fixed vertices, no tracker pseudo-GT',
              hidden_window_displacement_m=float(np.linalg.norm(xyz[50]-xyz[31],axis=-1).mean()),contact_steps_32_72=int(np.count_nonzero(arrays['contact_count'][32:72])),
              self_occluded_point_fraction=float(arrays['point_self_occluded_clean'][32:96].mean()),solver_warning_counts=warnings,
              constitutive_scope='Inextensible triangular sheet, zero bending stiffness; not a calibrated textile material',
              action_seconds=.1,render_wh=[128,128],material_identity='Eight canonical non-corner mesh vertices (five edge, three interior), fixed across frames and sources before test generation',
              pixel_convention='Integer center, principal point63.5,63.5',camera_position=data.cam_xpos[0].tolist(),camera_rotation=data.cam_xmat[0].tolist(),camera_fovy=float(model.cam_fovy[0]),
              physics_state_sha256=hashlib.sha256(q.tobytes()+v.tobytes()).hexdigest(),scene_sha256=sha256(output/'scene.xml'),
              episode_sha256=sha256(output/'episode.npz'),generator_sha256=sha256(__file__),reference_access='evaluator/supervised train targets only')
    write_json(output/'metadata.json',meta)
    print('CLOTH',regime,seed,'hidden',meta['self_occluded_point_fraction'],flush=True)
    return meta


def plan_dataset(config_path,output):
    config=read_json(config_path);output=Path(output).resolve();output.mkdir(parents=True,exist_ok=False);sources=[]
    for split,setting in config['splits'].items():
        for index in range(setting['sources']):
            regime=config['regimes'][index%len(config['regimes'])];seed=setting['seed_start']+index
            sources.append(dict(kind='cloth',regime=regime,seed=seed,split=split,output=str(output/split/'cloth'/regime/f'seed{seed}')))
    write_json(output/'manifest.json',dict(config=config,sources=sources,generator_sha256=sha256(__file__)))


def generate_dataset(manifest_path,shard=0,shards=1):
    manifest=read_json(manifest_path);assert manifest['generator_sha256']==sha256(__file__)
    sources=[s for s in manifest['sources'] if s['seed']%shards==shard];completed=[]
    for source in sources:
        root=Path(source['output'])
        if (root/'metadata.json').exists():
            meta=read_json(root/'metadata.json');assert meta['generator_sha256']==manifest['generator_sha256'] and sha256(root/'episode.npz')==meta['episode_sha256']
        else:generate_cloth(source['regime'],source['seed'],root)
        completed.append(source['output'])
        write_json(Path(manifest_path).parent/f'worker_{shard}of{shards}.json',dict(status='running',completed=completed,planned=len(sources)))
    write_json(Path(manifest_path).parent/f'worker_{shard}of{shards}.json',dict(status='completed',completed=completed,planned=len(sources)))
