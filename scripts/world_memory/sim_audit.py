"""Model-independent physical dataset integrity and source-split audit."""
from collections import Counter
from pathlib import Path
import hashlib

import numpy as np

from .core import read_json,sha256,write_json


def audit_sim(manifest_path,output):
    manifest=read_json(manifest_path)
    counts=Counter();groups={};identities={};motion=[];missing=[];invalid=[]
    for source in manifest['sources']:
        folder=Path(source['output'])
        if not (folder/'metadata.json').exists():missing.append(source);continue
        meta=read_json(folder/'metadata.json')
        assert meta['generator_sha256']==manifest['generator_sha256']
        assert sha256(folder/'episode.npz')==meta['episode_sha256']
        assert sha256(folder/'scene.xml')==meta['scene_sha256']
        with np.load(folder/'episode.npz') as data:
            assert data['rgb_clean'].shape==(200,128,128,3) and data['rgb_clean'].dtype==np.uint8
            xyz=data['material_positions_3d'];q=data['qpos'];v=data['qvel']
            assert xyz.shape==(200,8,3) and np.isfinite(xyz).all()
            if np.abs(xyz[:,:,:2]).max()>=.85 or xyz[:,:,2].max()>=(.6 if source['kind']=='cloth' else .4) or xyz[:,:,2].min()<=-.03:
                invalid.append(dict(source=source,min_xyz=xyz.min(axis=(0,1)).tolist(),max_xyz=xyz.max(axis=(0,1)).tolist()))
            assert np.isfinite(q).all() and np.isfinite(v).all()
            assert np.array_equal(data['source_frame_ids'],np.arange(200))
            assert np.allclose(data['timestamps'],np.arange(1,201)*.1)
            assert hashlib.sha256(q.tobytes()+v.tobytes()).hexdigest()==meta['physics_state_sha256']
            assert data['point_visible_clean'].shape==data['visibility_known'].shape==(200,8)
            if source['kind']=='rigid':
                distance=np.linalg.norm(xyz[:,:,None]-xyz[:,None,:],axis=-1)
                assert np.max(np.abs(distance-distance[:1]))<1e-10
            ids=tuple(meta['point_ids'])
            if source['kind'] in identities:assert identities[source['kind']]==ids
            else:identities[source['kind']]=ids
        group=meta['source_group']
        assert group not in groups,'Duplicate independent source'
        groups[group]=source['split']
        counts[(source['split'],source['kind'],source['regime'])]+=1
        motion.append(dict(split=source['split'],kind=source['kind'],regime=source['regime'],seed=source['seed'],
                           displacement32_50=meta['hidden_window_displacement_m'],contact_steps32_72=meta['contact_steps_32_72']))
    result=dict(status='failed_physical_bounds' if invalid else ('passed' if not missing else 'incomplete'),planned=len(manifest['sources']),audited=len(groups),
                counts=[dict(split=s,kind=k,regime=r,sources=n) for (s,k,r),n in sorted(counts.items())],
                missing=missing,invalid_physical_sources=invalid,motion=motion,manifest_sha256=sha256(manifest_path),
                scope='Reference integrity/source independence checks only; no model test performance inspected')
    write_json(Path(output)/'audit.json',result)
    print(f"SIM AUDIT {result['status']} {len(groups)}/{result['planned']}",flush=True)
    return result
