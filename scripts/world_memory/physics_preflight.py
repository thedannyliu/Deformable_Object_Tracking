"""Renderer-free, model-independent physical admissibility across all source seeds."""
from pathlib import Path
import numpy as np
import mujoco
from .sim import scene_xml,tool_command
from .core import read_json,write_json,code_version


def physics_preflight(manifest_path,output):
    manifest=read_json(manifest_path);rows=[]
    for source in manifest['sources']:
        kind=source['kind'];regime=source['regime'];rng=np.random.default_rng(source['seed'])
        nominal=rng.uniform([-.04,-.04],[.04,.04]);yaw=rng.uniform(-.35,.35)
        model=mujoco.MjModel.from_xml_string(scene_xml(kind,nominal,yaw));data=mujoco.MjData(model)
        for _ in range(100):mujoco.mj_step(model,data)
        initial_velocity=rng.uniform([.10,-.03],[.14,.03])
        target=[b for b in range(model.nbody) if (mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_BODY,b) or '').startswith(('target','rope'))]
        maximum=np.zeros(3);min_z=1.;max_speed=0.;warnings=0
        for frame in range(manifest['config']['frames']):
            data.mocap_pos[:]=tool_command(kind,regime,nominal,frame)
            if frame==20 and regime=='moving':
                free=[j for j in range(model.njnt) if model.jnt_type[j]==mujoco.mjtJoint.mjJNT_FREE]
                assert len(free)==1
                address=model.jnt_dofadr[free[0]];data.qvel[address:address+2]=initial_velocity
            for _ in range(20):
                mujoco.mj_step(model,data)
                positions=data.xpos[target]
                maximum=np.maximum(maximum,np.max(np.abs(positions),axis=0));min_z=min(min_z,float(positions[:,2].min()))
                max_speed=max(max_speed,float(np.max(np.abs(data.qvel[:3]))))
            warnings=max(warnings,int(sum(w.number for w in data.warning)))
        passed=bool(np.isfinite(data.qpos).all() and maximum[:2].max()<.8 and maximum[2]<.4 and min_z>-.03 and warnings==0)
        rows.append(dict(source=source,max_absolute_body_xyz=maximum.tolist(),minimum_body_z=min_z,max_root_speed=max_speed,warnings=warnings,passed=passed))
        if len(rows)%50==0:print(f'PHYSICS {len(rows)}/{len(manifest["sources"])} invalid={sum(not r["passed"] for r in rows)}',flush=True)
    result=dict(status='passed' if all(r['passed'] for r in rows) else 'failed',sources=len(rows),invalid=sum(not r['passed'] for r in rows),
                thresholds=dict(maximum_absolute_xy=.8,maximum_z=.4,minimum_z=-.03,physics_warnings=0),rows=rows,code=code_version(),
                scope='Physics/reference-only audit, no model predictions or held-out performance')
    write_json(Path(output)/'preflight.json',result)
    if result['status']!='passed':raise RuntimeError('Physical admissibility failed; do not train')
