"""Independent numerical checks on the research input boundary."""
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.core import ROOT
from scripts.world_memory.data import URDFKinematics, official_action_function


def test_urdf_fk_matches_independent_mujoco_engine():
    mujoco=pytest.importorskip('mujoco')
    asset=ROOT/'data/world_memory/assets/vx300s.urdf'
    if not asset.exists():
        pytest.skip('Pinned robot asset not acquired')
    kin=URDFKinematics(asset)
    # Build the physical six-joint chain in a separate engine, without meshes.
    model=ET.Element('mujoco')
    ET.SubElement(model,'compiler',angle='radian')
    parent=ET.SubElement(model,'worldbody')
    for index,joint in enumerate(kin.chain):
        origin=joint.find('origin')
        assert origin.get('rpy')=='0 0 0'
        body=ET.SubElement(parent,'body',pos=origin.get('xyz'))
        if joint.get('type')!='fixed':
            ET.SubElement(body,'joint',type='hinge',axis=joint.find('axis').get('xyz'))
            ET.SubElement(body,'geom',type='sphere',size='.01',mass='.1')
        parent=body
    ET.SubElement(parent,'site',name='ee_arm',size='.001')
    m=mujoco.MjModel.from_xml_string(ET.tostring(model,encoding='unicode'))
    d=mujoco.MjData(m)
    generator=np.random.default_rng(0)
    for q in generator.uniform(-1,1,(32,6)):
        d.qpos[:]=q
        mujoco.mj_forward(m,d)
        reference=np.eye(4)
        reference[:3,3]=d.site_xpos[0]
        reference[:3,:3]=d.site_xmat[0].reshape(3,3)
        assert np.allclose(kin.compute_fk_from_link_idx(np.r_[q,0,0],[0])[0],reference,atol=1e-10)


def test_official_rope_conditioning_applies_clips_and_preserves_gripper_units():
    source=ROOT/'external/interactive_world_sim'
    if not source.exists():
        pytest.skip('Pinned upstream source not acquired')
    class KnownFK:
        sapien_eef_idx=0
        def compute_fk_from_link_idx(self,q,indices):
            t=np.eye(4);t[:3,3]=[.8,.4,.3]
            return [t]
    convert=official_action_function()
    from interactive_world_sim.utils.aloha_conts import MASTER_GRIPPER_JOINT_UNNORMALIZE_FN,PUPPET_GRIPPER_JOINT_NORMALIZE_FN
    q=np.zeros(14)
    for robot in range(2):
        q[7*robot+6]=MASTER_GRIPPER_JOINT_UNNORMALIZE_FN(PUPPET_GRIPPER_JOINT_NORMALIZE_FN(.5))
    bases=np.tile(np.eye(4),(2,1,1))
    result=convert(q,'bimanual_rope',bases,KnownFK())
    assert result.shape==(1,8)
    assert np.allclose(result.reshape(2,4),[[.4,.15,.16,.5],[.4,.15,.16,.5]])


def test_zero_target_action_schedule_is_rejected_before_model_execution():
    torch=pytest.importorskip('torch')
    pytest.importorskip('omegaconf')
    from scripts.world_memory.iws import IWSAdapter
    adapter=IWSAdapter.__new__(IWSAdapter)
    with pytest.raises(ValueError,match='misalignment'):
        adapter.step(torch.zeros((1,9,4,32,32)),np.zeros((9,4)),seed=0,frame=10)
