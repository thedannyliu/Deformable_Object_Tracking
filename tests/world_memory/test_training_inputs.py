"""Check paired observation corruption and exclusion of physical reference."""
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.training import SimulationInputs


def test_clean_and_occluded_training_share_actions_without_exposing_reference(tmp_path):
    rgb=np.broadcast_to(np.arange(200,dtype=np.uint8)[:,None,None,None],(200,128,128,3)).copy()
    controls=np.arange(1200,dtype=np.float32).reshape(200,6)/100
    np.savez_compressed(tmp_path/'episode.npz',rgb_clean=rgb,robot_actions=controls,
                        material_positions_3d=np.full((200,8,3),1234567.))
    source=[{'output':str(tmp_path)}]
    clean=iter(SimulationInputs(source,seed=0,stage=2,condition='clean'))
    occluded=iter(SimulationInputs(source,seed=0,stage=2,condition='occlusion'))
    hidden=0
    for _ in range(100):
        a,b=next(clean),next(occluded)
        assert set(a)==set(b)=={'obs','action'}
        assert np.array_equal(a['action'][:,:6],b['action'][:,:6])
        assert a['obs']['camera_0_color'].shape==(10,3,128,128)
        assert np.array_equal(a['obs']['camera_0_color'][:,:,0,0],b['obs']['camera_0_color'][:,:,0,0])
        active=b['action'][:,-1].numpy().astype(bool)
        frames=(a['obs']['camera_0_color'][:,0,0,0].numpy()*255).round().astype(int)
        assert np.all((frames[active]>=32)&(frames[active]<72))
        if active.any():
            hidden+=int(active.sum())
            assert np.allclose(b['obs']['camera_0_color'][active,:,64,64],127/255)
    assert hidden>0
