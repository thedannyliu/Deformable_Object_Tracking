"""Observation-only episodes and audited real-robot action conditioning."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import ast
import sys
import xml.etree.ElementTree as ET

import cv2
import h5py
import numpy as np
from scipy.spatial.transform import Rotation

from .acquire import TASKS
from .core import ROOT, read_json, sha256, write_json


class URDFKinematics:
    """Mesh-free FK of the exact six-joint chain used by upstream KinHelper.

    Gripper joints cannot move ee_arm_link. The independent MuJoCo reference is
    exercised by the engineering tests, rather than substituting recorded commands.
    """
    sapien_eef_idx = 0

    def __init__(self, path: Path):
        root = ET.parse(path).getroot()
        by_child = {j.find('child').get('link'): j for j in root.findall('joint')}
        chain = []
        link = 'vx300s/ee_arm_link'
        while link in by_child:
            joint = by_child[link]
            chain.append(joint)
            link = joint.find('parent').get('link')
        self.chain = list(reversed(chain))
        if [j.get('name') for j in self.chain if j.get('type') != 'fixed'] != [
                'waist', 'shoulder', 'elbow', 'forearm_roll', 'wrist_angle', 'wrist_rotate']:
            raise ValueError('Unexpected robot joint chain')

    def compute_fk_from_link_idx(self, qpos, indices):
        if indices != [self.sapien_eef_idx]:
            raise ValueError('Only ee_arm_link is supported')
        transform = np.eye(4)
        index = 0
        for joint in self.chain:
            origin = joint.find('origin')
            offset = np.eye(4)
            if origin is not None:
                offset[:3, 3] = np.fromstring(origin.get('xyz', '0 0 0'), sep=' ')
                offset[:3, :3] = Rotation.from_euler('xyz', np.fromstring(origin.get('rpy', '0 0 0'), sep=' ')).as_matrix()
            transform = transform @ offset
            if joint.get('type') != 'fixed':
                axis = np.fromstring(joint.find('axis').get('xyz'), sep=' ')
                rotation = np.eye(4)
                rotation[:3, :3] = Rotation.from_rotvec(axis * qpos[index]).as_matrix()
                transform = transform @ rotation
                index += 1
        return [transform]


def official_action_function():
    """Execute the original conversion function without importing robot hardware.

    Only its KinHelper type annotation is removed; the function body and upstream
    gripper constants are used verbatim. No model operation is replaced.
    """
    root = ROOT/'external/interactive_world_sim'
    sys.path.insert(0, str(root)) if str(root) not in sys.path else None
    from interactive_world_sim.utils import aloha_conts
    source = (root/'interactive_world_sim/utils/action_utils.py').read_text()
    tree = ast.parse(source)
    function = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'joint_pos_to_action_primitive')
    for arg in function.args.args:
        arg.annotation = None
    namespace = {'np': np, **vars(aloha_conts)}
    exec(compile(ast.Module(body=[function], type_ignores=[]), '<upstream_action_conversion>', 'exec'), namespace)
    return namespace['joint_pos_to_action_primitive']


@dataclass(frozen=True)
class ObservationEpisode:
    rgb: np.ndarray
    conditioning: np.ndarray
    raw_commands: np.ndarray
    source_frames: np.ndarray
    timestamps: np.ndarray
    metadata: dict


def prepare_episode(task: str, episode: int) -> Path:
    if task not in TASKS or not 0 <= episode < 5:
        raise ValueError('Unregistered real-data source')
    source = ROOT/f'data/world_memory/iws_real/{task}/val/episode_{episode}.hdf5'
    target = ROOT/f'data/world_memory/iws_prepared/{task}/episode_{episode}'
    asset = ROOT/'data/world_memory/assets/vx300s.urdf'
    action_file = ROOT/'external/interactive_world_sim/interactive_world_sim/utils/action_utils.py'
    expected = {'source_sha256': sha256(source), 'urdf_sha256': sha256(asset), 'action_code_sha256': sha256(action_file),
                'adapter_sha256': sha256(__file__)}
    if (target/'metadata.json').exists():
        old = read_json(target/'metadata.json')
        if not all(old.get(k) == v for k, v in expected.items()):
            raise ValueError('Prepared source changed; select a new dataset version')
        for name in ['rgb.npy', 'actions.npz']:
            if sha256(target/name) != old['output_sha256'][name]:
                raise ValueError('Prepared output changed')
        return target
    convert = official_action_function()
    kin = URDFKinematics(asset)
    from interactive_world_sim.utils.aloha_conts import MASTER_GRIPPER_JOINT_UNNORMALIZE_FN, PUPPET_GRIPPER_JOINT_NORMALIZE_FN
    camera = 'camera_1_color' if task == 'pusht' else 'camera_0_color'
    mode = 'bimanual_push' if task == 'pusht' else 'bimanual_rope'
    with h5py.File(source) as f:
        raw = f['action'][:]
        joints = f['obs/joint_pos'][:].astype(float)
        bases = f['obs/world_t_robot_base'][:]
        frames = f[f'obs/images/{camera}'][:]
        timestamps = f['timestamp'][:]
        actions = []
        for q, base in zip(joints, bases):
            q = q.copy()
            for robot in range(2):
                q[robot*7+6] = MASTER_GRIPPER_JOINT_UNNORMALIZE_FN(PUPPET_GRIPPER_JOINT_NORMALIZE_FN(q[robot*7+6]))
            actions.append(convert(q, mode, base, kin)[0])
    conditioning = np.asarray(actions, np.float32)
    height, width = frames.shape[1:3]
    side = min(height, width)
    y0, x0 = (height-side)//2, (width-side)//2
    # Upstream yixuan center_crop is verified separately before E0 acceptance.
    rgb = np.stack([cv2.resize(x[y0:y0+side, x0:x0+side], (128,128), interpolation=cv2.INTER_AREA) for x in frames])
    if conditioning.shape != raw.shape or len(rgb) != len(conditioning) or not np.isfinite(conditioning).all():
        raise ValueError('Action/image dimensions or finite check failed')
    target.mkdir(parents=True, exist_ok=False)
    np.save(target/'rgb.npy', rgb)
    np.savez_compressed(target/'actions.npz', conditioning=conditioning, raw_commands=raw,
                        source_frames=np.arange(len(rgb)), timestamps=timestamps)
    transform = np.array([[128/side,0,(-x0+.5)*128/side-.5], [0,128/side,(-y0+.5)*128/side-.5],[0,0,1]])
    metadata = dict(expected, task=task, episode=episode, source_group=f'iws_mini_val/{task}/{episode}',
                    split='development_only', camera=camera, action_mode=mode,
                    conditioning_kind='measured robot FK at image timestamp; not raw commands',
                    target_alignment='predict observation at t using conditioning slots ending at t',
                    source_wh=[width,height], crop_xywh=[x0,y0,side,side], resize_matrix=transform.tolist(),
                    frames=len(rgb), action_dim=conditioning.shape[-1],
                    timestamp_delta_median=float(np.median(np.diff(timestamps))),
                    raw_conditioning_max_difference=float(np.max(np.abs(conditioning-raw))),
                    output_sha256={n:sha256(target/n) for n in ['rgb.npy','actions.npz']})
    write_json(target/'metadata.json', metadata)
    return target


def load_episode(task: str, episode: int) -> ObservationEpisode:
    root = prepare_episode(task, episode)
    data = np.load(root/'actions.npz')
    return ObservationEpisode(np.load(root/'rgb.npy'), data['conditioning'], data['raw_commands'],
                              data['source_frames'], data['timestamps'], read_json(root/'metadata.json'))
