"""Development-only matched left/right folds, common post-release controls.

The scene, mesh and equality topology are identical across A/B. Four temporary
grasp constraints are released together before a shared paddle trajectory.
No state-dependent action, future GT initialization or source filtering.
"""
from pathlib import Path
import numpy as np
from .core import read_json,write_json,sha256,code_version,runtime
from .natural import covered_by_box,longest_run
from .sim import _project

POINT_IDS=np.array([18,22,26,36,40,54,58,62])
BOARD_CENTER=np.array([0.,0.,.35])
BOARD_HALF=np.array([.4,.22,.01])


def matched_scene(center, settings=None):
    settings=settings or {}
    x,y=center
    corners=[(0,-1,-1),(8,-1,1),(72,1,-1),(80,1,1)]
    grips=''.join(f'<body name="grip{k}" mocap="true" pos="{x+sx*.15} {y+sy*.15} .03"><geom type="sphere" size=".012" rgba=".85 .35 .12 1" contype="0" conaffinity="0"/></body>' for k,(_,sx,sy) in enumerate(corners))
    equality=''.join(f'<connect name="grasp{k}" body1="cloth_{vertex}" body2="grip{k}" anchor="0 0 0" solref=".02 1"/>' for k,(vertex,_,_) in enumerate(corners))
    uv=' '.join(f'{i/8} {j/8}' for i in range(9) for j in range(9))
    edge_solref=' '.join(map(str,settings.get('edge_solref',[.02,1])))
    edge_solimp=' '.join(map(str,settings.get('edge_solimp',[.9,.95,.001])))
    return f'''<mujoco><compiler angle="radian"/><option timestep=".001" integrator="implicitfast" solver="Newton" iterations="80" jacobian="sparse"/>
    <visual><global offwidth="128" offheight="128"/></visual>
    <asset><texture name="sheettex" type="2d" builtin="checker" width="256" height="256" rgb1=".10 .30 .65" rgb2=".3 .55 .9"/><material name="sheetmat" texture="sheettex" texrepeat="2 2"/></asset>
    <default><geom friction=".15 .005 .001" solref=".02 1"/></default>
    <worldbody><light pos="0 0 2" dir="0 0 -1" diffuse=".8 .8 .8" ambient=".35 .35 .35" castshadow="false"/>
    <camera name="view" pos="0 0 1.8" xyaxes="1 0 0 0 1 0" fovy="50"/>
    <geom name="table" type="plane" size="1 1 .1" rgba=".78 .76 .72 1"/>
    <geom name="visual_baffle" type="box" pos="0 0 .35" size=".4 .22 .01" rgba=".30 .36 .42 1" contype="0" conaffinity="0" group="5"/>
    {grips}<body name="paddle" mocap="true" pos="{x} -.65 .06"><geom name="paddle_geom" type="box" size=".22 .025 .06" rgba=".85 .35 .12 1"/></body>
    <flexcomp name="cloth" type="grid" count="9 9 1" spacing=".0375 .0375 .0375" pos="{x} {y} .03" dim="2" mass=".05" radius=".004" material="sheetmat" texcoord="{uv}">
    <edge equality="true" damping=".01" solref="{edge_solref}" solimp="{edge_solimp}"/><contact selfcollide="auto" friction=".15 .005 .001" solref=".02 1"/>
    </flexcomp></worldbody><equality>{equality}</equality></mujoco>'''


def command(center, variant, frame):
    if variant not in ['left_over_right','right_over_left']:
        raise ValueError('Unknown fold variant')
    x,y=center
    grips=np.array([[x+sx*.15,y+sy*.15,.03] for sx,sy in [(-1,-1),(-1,1),(1,-1),(1,1)]])
    phase=np.clip((frame-10)/40,0,1)
    left=variant=='left_over_right';moving=[0,1] if left else [2,3]
    grips[moving,0]+= (.28 if left else -.28)*phase
    grips[moving,2]+=.23*np.sin(np.pi*phase)
    # Center the final overlapping halves without changing material IDs.
    grips[:,0]+=(-.075 if left else .075)*np.clip((frame-50)/15,0,1)
    active=frame<75
    if not active:
        grips=np.array([[-.6,-.65,.6],[-.6,.65,.6],[.6,-.65,.6],[.6,.65,.6]])
    paddle=np.array([x,-.65+.95*np.clip((frame-90)/100,0,1),.06])
    return np.concatenate([grips,paddle[None]]),active


def set_grasps_active(eq_active, grasp_ids, active):
    """Only the four actuator grasps change; preserve mesh equalities."""
    eq_active[grasp_ids]=int(active)


def trajectory(seed, variant, frames=230, failure_path=None, settings=None):
    import mujoco
    rng=np.random.default_rng(seed);center=np.array([rng.uniform(-.015,.015),-.45+rng.uniform(-.005,.005)])
    xml=matched_scene(center,settings)
    if failure_path is not None:
        (Path(failure_path)/'scene.xml').write_text(xml)
    model=mujoco.MjModel.from_xml_string(xml);data=mujoco.MjData(model)
    grasp_ids=np.array([mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_EQUALITY,f'grasp{k}') for k in range(4)])
    assert len(set(grasp_ids))==4 and (grasp_ids>=0).all()
    assert all(model.eq_type[i]==mujoco.mjtEq.mjEQ_CONNECT for i in grasp_ids)
    mesh_equalities=np.flatnonzero(model.eq_type==mujoco.mjtEq.mjEQ_FLEX)
    assert len(mesh_equalities)==1
    edges=model.flex_edge.copy();rest=model.flexedge_length0.copy()
    for _ in range(100):mujoco.mj_step(model,data)
    initial_qpos=data.qpos.copy();initial_qvel=data.qvel.copy()
    arrays={key:[] for key in ['vertices','xyz','uv','qpos','qvel','actions','eq_active','covered_vertices','contacts','maximum_edge_relative_error']}
    for frame in range(frames):
        action,active=command(center,variant,frame);data.mocap_pos[:]=action
        set_grasps_active(data.eq_active,grasp_ids,active)
        assert data.eq_active[mesh_equalities].all(), 'Mesh inextensibility must remain active'
        contacts=0
        for _ in range(100):mujoco.mj_step(model,data);contacts+=data.ncon
        mujoco.mj_forward(model,data)
        vertices=data.flexvert_xpos.copy();points=vertices[POINT_IDS];uv,_=_project(model,data,points)
        strain=float(np.max(np.abs(np.linalg.norm(vertices[edges[:,0]]-vertices[edges[:,1]],axis=-1)/rest-1)))
        if not np.isfinite(vertices).all() or np.abs(vertices[:,:2]).max()>.9 or vertices[:,2].min()<-.02 or vertices[:,2].max()>.55 or strain>.05:
            if failure_path is not None:
                np.savez_compressed(Path(failure_path)/'failed_state.npz',qpos=data.qpos.copy(),qvel=data.qvel.copy(),vertices=vertices,actions=action,eq_active=data.eq_active.copy())
                write_json(Path(failure_path)/'failure.json',dict(seed=seed,variant=variant,frame=frame,reason='physical admissibility'))
            raise RuntimeError(f'Invalid matched-cloth physics at frame{frame}')
        if failure_path is not None and frame%10==0:
            write_json(Path(failure_path)/'progress.json',dict(frame=frame,frames=frames,maximum_edge_relative_error=strain,**runtime()))
        values=dict(vertices=vertices,xyz=points,uv=uv,qpos=data.qpos.copy(),qvel=data.qvel.copy(),
                    actions=np.r_[action.reshape(-1),float(active)],eq_active=data.eq_active.copy(),
                    covered_vertices=covered_by_box(data.cam_xpos[0],vertices,BOARD_CENTER,BOARD_HALF),contacts=contacts,
                    maximum_edge_relative_error=strain)
        for key,value in values.items():arrays[key].append(value)
    arrays={key:np.asarray(value) for key,value in arrays.items()}
    arrays.update(initial_qpos=initial_qpos,initial_qvel=initial_qvel,camera=data.cam_xpos[0].copy(),
                  triangles=model.flex_elem.reshape(-1,3).copy(),material_vertex_ids=POINT_IDS,
                  material_edges=edges,rest_edge_lengths=rest,grasp_equality_ids=grasp_ids,mesh_equality_ids=mesh_equalities,
                  source_frame_ids=np.arange(frames),timestamps=(np.arange(frames)+1)*.1,
                  board_center=BOARD_CENTER,board_half=BOARD_HALF)
    return xml,arrays,[int(w.number) for w in data.warning]


def pilot(config_path,output):
    config=read_json(config_path);output=Path(output);output.mkdir(parents=True,exist_ok=False)
    report=dict(status='running',role='development_only_matched_cloth_GT_no_model',config=config,
                config_sha256=sha256(config_path),code=code_version(),pairs=[],**runtime())
    write_json(output/'report.json',report)
    for seed in config['seeds']:
        folder=output/f'seed{seed}';folder.mkdir();pair=dict(seed=seed,status='running',variants=[])
        report['pairs'].append(pair)
        try:
            worlds=[]
            for variant in ['left_over_right','right_over_left']:
                case=folder/variant;case.mkdir();xml,a,warnings=trajectory(seed,variant,config['frames'],case,config)
                (case/'scene.xml').write_text(xml);np.savez_compressed(case/'trajectory.npz',**a)
                pair['variants'].append(dict(variant=variant,path=str(case),scene_sha256=sha256(case/'scene.xml'),trajectory_sha256=sha256(case/'trajectory.npz'),warnings=warnings))
                worlds.append(a)
            a,b=worlds
            assert pair['variants'][0]['scene_sha256']==pair['variants'][1]['scene_sha256']
            for key in ['initial_qpos','initial_qvel','material_vertex_ids']:
                np.testing.assert_array_equal(a[key],b[key])
            np.testing.assert_array_equal(a['actions'][75:],b['actions'][75:])
            np.testing.assert_array_equal(a['eq_active'],b['eq_active'])
            inside=[((v['uv']>=0)&(v['uv']<128)).all((1,2)) for v in worlds]
            full=a['covered_vertices'].all(1)&b['covered_vertices'].all(1)&inside[0]&inside[1]
            s,e=longest_run(full)
            clear=(~a['covered_vertices'].any(1))&(~b['covered_vertices'].any(1))&inside[0]&inside[1]&(np.arange(config['frames'])>=e)
            rs,re=longest_run(clear)
            contrast=np.linalg.norm(a['xyz']-b['xyz'],axis=-1).mean(1)
            # Left/right material rows are defined by initial grid IDs, never reassigned.
            order=[float(v['vertices'][74,:36,2].mean()-v['vertices'][74,45:,2].mean()) for v in worlds]
            hidden=float(contrast[s:e].mean()) if e>s else 0.
            reveal=float(contrast[rs:re].mean()) if re>rs else 0.
            prefix=bool(not a['covered_vertices'][:32].any() and not b['covered_vertices'][:32].any())
            maxstrain=max(float(v['maximum_edge_relative_error'].max()) for v in worlds)
            passed=bool(prefix and s>=75 and e-s>=10 and re-rs>=10 and hidden>=.02 and reveal>=.02 and order[0]>.002 and order[1]<-.002 and maxstrain<=.05 and not any(w for v in pair['variants'] for w in v['warnings']))
            pair.update(status='completed_GT_measurements',passed=passed,initial_state_exact=True,scene_exact=True,
                        post_release_actions_exact=True,equality_schedule_exact=True,prefix32_all_vertices_uncovered=prefix,
                        common_full_vertex_interval=[s,e],common_clear_reappearance_interval=[rs,re],
                        hidden_mean_material_contrast_m=hidden,reappearance_mean_material_contrast_m=reveal,
                        pre_release_left_minus_right_mean_height_m=order,
                        maximum_edge_relative_error=maxstrain,
                        visibility_scope='All81mesh-vertex camera rays; exact RGB matching/pixel/depth verification still required')
        except Exception as error:
            pair.update(status='failed',passed=False,error=repr(error))
        write_json(folder/'pair.json',pair);write_json(output/'report.json',report)
        print('MATCHED CLOTH',pair,flush=True)
    report['status']='completed_development_measurements';report['all_development_pairs_passed']=all(p.get('passed',False) for p in report['pairs'])
    write_json(output/'report.json',report)
