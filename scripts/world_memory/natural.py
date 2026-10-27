"""Development-only physics gate for a fixed3D visual baffle; no learned model.

Legacy scenes/data remain immutable. Geometry-based query occlusion is a pilot
diagnostic; renderer pixel visibility still needs separate validation.
"""
from pathlib import Path
import xml.etree.ElementTree as ET

import numpy as np

from .core import code_version, runtime, sha256, write_json, read_json
from .sim import scene_xml, _material_points, _project


BAFFLE_CENTER = np.array([0., 0., .16])
BAFFLE_HALF = np.array([.4, .09, .01])


def longest_run(values):
    padded = np.r_[False, np.asarray(values, bool), False]
    starts = np.flatnonzero(~padded[:-1] & padded[1:])
    stops = np.flatnonzero(padded[:-1] & ~padded[1:])
    if not len(starts):
        return 0, 0
    index = int(np.argmax(stops-starts))
    return int(starts[index]), int(stops[index])


def covered_by_box(camera, points, center=BAFFLE_CENTER, half=BAFFLE_HALF):
    """Segment-box intersection between the camera and each material point."""
    camera = np.asarray(camera, float)
    points = np.asarray(points, float)
    direction = points-camera
    low, high = center-half, center+half
    near = np.zeros(points.shape[:-1])
    far = np.ones(points.shape[:-1])
    valid = np.ones(points.shape[:-1], bool)
    for axis in range(3):
        parallel = np.abs(direction[..., axis]) < 1e-12
        valid &= ~parallel | ((camera[axis] >= low[axis]) & (camera[axis] <= high[axis]))
        inverse = np.divide(1., direction[..., axis], out=np.zeros_like(near), where=~parallel)
        first = (low[axis]-camera[axis])*inverse
        last = (high[axis]-camera[axis])*inverse
        near = np.maximum(near, np.where(parallel, -np.inf, np.minimum(first, last)))
        far = np.minimum(far, np.where(parallel, np.inf, np.maximum(first, last)))
    return valid & (near <= far) & (far > 0) & (near < 1)


def development_scene(kind, seed, tool='cylinder', bend=2e5, baffle=True, settings=None):
    settings = settings or {}
    rng = np.random.default_rng(seed)
    center = np.array([rng.uniform(-.02, .02), settings.get('initial_y', -.25)+rng.uniform(-.01, .01)])
    xml = ET.fromstring(scene_xml(kind, center, rng.uniform(-.12, .12)+settings.get('yaw_offset', {}).get(kind, 0)))
    if kind == 'rope':
        xml.find(".//config[@key='bend']").set('value', str(bend))
        xml.find(".//config[@key='twist']").set('value', str(bend/2))
    for name in ['left_tool', 'right_tool']:
        geom = xml.find(f".//geom[@name='{name}']")
        geom.set('type', tool)
        sizes = {'sphere': '.028', 'cylinder': '.028 .06',
                 'box': ' '.join(map(str, settings.get('paddle_half', [.16, .025, .06])))}
        if tool not in sizes:
            raise ValueError('Unknown development tool')
        geom.set('size', sizes[tool])
    for name,key in [('wall_front','front_wall_y'),('wall_back','back_wall_y')]:
        if key in settings:
            xml.find(f".//geom[@name='{name}']").set('pos', f"0 {settings[key]} .05")
    if baffle:
        location = settings.get('baffle_center', BAFFLE_CENTER)
        half = settings.get('baffle_half', BAFFLE_HALF)
        if np.asarray(location).shape != (3,) or np.asarray(half).shape != (3,) or np.any(np.asarray(half) <= 0):
            raise ValueError('Invalid baffle dimensions')
        ET.SubElement(xml.find('worldbody'), 'geom', dict(name='visual_baffle', type='box',
            pos=' '.join(map(str, location)), size=' '.join(map(str, half)), rgba='.30 .36 .42 1',
            contype='0', conaffinity='0', group='5'))
    return ET.tostring(xml, encoding='unicode'), center


def development_action(kind, tool, center, frame, settings=None):
    settings = settings or {}
    phase = np.clip((frame-settings.get('motion_start_frame', 20))/settings.get('motion_frames', 100), 0, 1)
    y = center[1]-settings.get('tool_start_offset', {}).get(kind, .08)+settings.get('travel_y', .65)*phase
    lag = settings.get('tool_lag', .07)*np.sin(np.pi*phase) if kind == 'rope' else 0.
    z = settings.get('tool_z', .06 if tool in {'cylinder', 'box'} else .035)
    x = settings.get('tool_x', {}).get(kind, .12 if kind == 'rope' else .10)
    if 'withdraw_start' in settings:
        start = settings['withdraw_start']
        z += .30*np.clip((frame-start)/6, 0, 1)
        spread = np.clip((frame-start-6)/12, 0, 1)
        x = x*(1-spread)+.60*spread
    return np.array([[center[0]-x, y+lag, z], [center[0]+x, y, z]])


def _trajectory(kind, seed, tool, bend, baffle, settings=None):
    import mujoco
    settings = settings or {}
    xml, center = development_scene(kind, seed, tool, bend, baffle, settings)
    model = mujoco.MjModel.from_xml_string(xml)
    data = mujoco.MjData(model)
    for _ in range(100):
        mujoco.mj_step(model, data)
    mujoco.mj_forward(model, data)
    names = ['stem', 'cap'] if kind == 'rigid' else [mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, g)
             for g in range(model.ngeom) if (mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, g) or '').startswith('rope')]
    geoms = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, name) for name in names]
    tools = [mujoco.mj_name2id(model, mujoco.mjtObj.mjOBJ_GEOM, name) for name in ['left_tool', 'right_tool']]
    ids, offsets = _material_points(model, data, kind, geoms)
    positions, projections, states, velocities, actions, contacts = [], [], [], [], [], []
    for frame in range(160):
        action = development_action(kind, tool, center, frame, settings)
        data.mocap_pos[:] = action
        contact = 0
        for _ in range(20):
            mujoco.mj_step(model, data)
            contact += sum((int(c.geom1) in geoms and int(c.geom2) in tools)
                           or (int(c.geom2) in geoms and int(c.geom1) in tools) for c in data.contact)
        # Capture an explicitly forwarded post-integration state and timestamp.
        mujoco.mj_forward(model, data)
        points = data.geom_xpos[ids]+np.einsum('nij,nj->ni', data.geom_xmat[ids].reshape(-1, 3, 3), offsets)
        positions.append(points.copy())
        projections.append(_project(model, data, points)[0])
        states.append(data.qpos.copy())
        velocities.append(data.qvel.copy())
        actions.append(action.reshape(-1))
        contacts.append(contact)
    return dict(xml=xml, xyz=np.asarray(positions), uv=np.asarray(projections),
                qpos=np.asarray(states), qvel=np.asarray(velocities), actions=np.asarray(actions),
                contacts=np.asarray(contacts), camera=data.cam_xpos[0].copy(),
                material_geom_ids=ids.copy(), material_local_offsets=offsets.copy(),
                point_ids=[f'{kind}/{mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, g)}/surface{i}' for i, g in enumerate(ids)],
                baffle_center=np.asarray(settings.get('baffle_center', BAFFLE_CENTER)),
                baffle_half=np.asarray(settings.get('baffle_half', BAFFLE_HALF)),
                warnings=[int(w.number) for w in data.warning])


def source_selection(settings, shard=0, shards=1):
    seeds=settings.get('seeds',[40000,40001,40002])
    kinds=settings.get('kinds',['rope','rigid'])
    if not seeds or len(set(seeds))!=len(seeds) or any(type(s) is not int or s<0 for s in seeds):
        raise ValueError('Distinct nonnegative physical seeds required')
    if not kinds or len(set(kinds))!=len(kinds) or not set(kinds)<={'rope','rigid'}:
        raise ValueError('Invalid natural-scene kinds')
    if type(shards) is not int or type(shard) is not int or shards<1 or not 0<=shard<shards:
        raise ValueError('Invalid source shard')
    return kinds,[s for s in seeds if s%shards==shard]


def pilot(output, config_path=None, shard=0, shards=1):
    """All prespecified candidates and failures retained; no held-out selection."""
    output = Path(output)
    output.mkdir(parents=True, exist_ok=False)
    settings = read_json(config_path) if config_path else {}
    kinds,seeds=source_selection(settings,shard,shards)
    if not seeds:raise ValueError('Empty source shard')
    candidates = [('sphere_legacy_bend', 'sphere', 2e5), ('cylinder_legacy_bend', 'cylinder', 2e5),
                  ('cylinder_bend20k', 'cylinder', 2e4), ('cylinder_bend2k', 'cylinder', 2e3)]
    candidates = settings.get('candidates', candidates)
    rigid_candidates = settings.get('rigid_candidates') or [candidates[min(1, len(candidates)-1)]]
    report = dict(status='running', role=settings.get('role','development_only_no_models'), rows=[],
                  candidate_order=candidates, seeds=seeds, kinds=kinds,shard=shard,shards=shards,settings=settings,
                  config_sha256=sha256(config_path) if config_path else None, code=code_version(), **runtime(),
                  gate=dict(min_consecutive_full_query_frames=10, min_consecutive_reappeared_frames=10,
                            min_full_interval_displacement_m=.03, min_rope_pair_change_m=.01,
                            max_clean_occluded_physics_delta=1e-12),
                  visibility_scope='Geometric baffle coverage of8fixedqueries, not renderer pixel fraction or self-visibility')
    write_json(output/'report.json', report)
    for kind in kinds:
        for name, tool, bend in candidates if kind == 'rope' else rigid_candidates:
            for seed in report['seeds']:
                case = output/kind/name/f'seed{seed}'
                case.mkdir(parents=True)
                try:
                    actual = _trajectory(kind, seed, tool, bend, True, settings)
                    clean = _trajectory(kind, seed, tool, bend, False, settings)
                    covered = covered_by_box(actual['camera'], actual['xyz'], actual['baffle_center'], actual['baffle_half'])
                    in_frame = ((actual['uv'] >= 0) & (actual['uv'] < 128)).all((1, 2))
                    full = covered.all(1) & in_frame
                    first, stop = longest_run(full)
                    after = np.arange(160) >= stop
                    clear = (~covered.any(1)) & after & in_frame
                    clear_start, clear_stop = longest_run(clear)
                    distances = np.linalg.norm(actual['xyz'][:, :, None]-actual['xyz'][:, None, :], axis=-1)
                    upper = np.triu_indices(8, 1)
                    shape = np.abs(distances-distances[0])[:, upper[0], upper[1]].mean(1)
                    movement = float(np.linalg.norm(actual['xyz'][stop-1]-actual['xyz'][first], axis=-1).mean()) if stop > first else 0.
                    hidden_shape = float(np.abs(distances[first:stop]-distances[first])[:, upper[0], upper[1]].mean(1).max()) if stop > first else 0.
                    delta = max(float(np.max(np.abs(actual[key]-clean[key]))) for key in ['qpos', 'qvel', 'xyz'])
                    finite = all(np.isfinite(actual[key]).all() for key in ['qpos', 'qvel', 'xyz'])
                    bounds = bool(np.abs(actual['xyz'][:, :, :2]).max() < .8 and actual['xyz'][:, :, 2].min() > -.03 and actual['xyz'][:, :, 2].max() < .4)
                    below_board = bool(actual['xyz'][:, :, 2].max() < actual['baffle_center'][2]-actual['baffle_half'][2]-.01)
                    uncovered_prefix32 = bool(((~covered.any(1)) & in_frame)[:32].all())
                    passed = bool(finite and bounds and below_board and not any(actual['warnings']) and delta <= 1e-12
                                  and uncovered_prefix32
                                  and first >= 32 and stop-first >= 10 and clear_stop-clear_start >= 10
                                  and (kind != 'rope' or hidden_shape >= settings.get('min_hidden_pair_change_m', 0))
                                  and movement >= .03 and (kind == 'rigid' or shape.max() >= .01))
                    row = dict(kind=kind, candidate=name, seed=seed, passed=passed,
                               full_query_frames=int(full.sum()), partial_query_frames=int((covered.any(1) & ~full).sum()),
                               consecutive_full_interval=[first, stop], consecutive_reappeared_interval=[clear_start, clear_stop],
                               reappeared_query_frames=int(clear.sum()), below_board=below_board,
                               uncovered_prefix32=uncovered_prefix32,
                               hidden_displacement_m=movement, maximum_mean_pair_distance_change_m=float(shape.max()),
                               hidden_interval_max_mean_pair_change_m=hidden_shape,
                               maximum_clean_occluded_physics_delta=delta, finite=finite, bounds=bounds,
                               warnings=actual['warnings'], hidden_contact_frames=int(np.count_nonzero(actual['contacts'][full])))
                    np.savez_compressed(case/'trajectory.npz', **{k: actual[k] for k in ['xyz', 'uv', 'qpos', 'qvel', 'actions', 'contacts']},
                                        camera=actual['camera'], baffle_center=actual['baffle_center'], baffle_half=actual['baffle_half'],
                                        material_geom_ids=actual['material_geom_ids'], material_local_offsets=actual['material_local_offsets'],
                                        baffle_covered_queries=covered, source_frame_ids=np.arange(160), timestamps=(np.arange(160)+1)*.1)
                    (case/'scene.xml').write_text(actual['xml'])
                    row.update(trajectory_sha256=sha256(case/'trajectory.npz'), scene_sha256=sha256(case/'scene.xml'), point_ids=actual['point_ids'])
                except Exception as error:
                    row = dict(kind=kind, candidate=name, seed=seed, passed=False, error=repr(error))
                report['rows'].append(row)
                write_json(case/'result.json', row)
                write_json(output/'report.json', report)
                print('NATURAL DEVELOPMENT', row, flush=True)
    report['status'] = 'completed_development_measurements'
    report['selected_candidates'] = {kind: next((name for name, _, _ in (candidates if kind == 'rope' else rigid_candidates)
        if len([r for r in report['rows'] if r['kind'] == kind and r['candidate'] == name]) == len(seeds)
        and all(r['passed'] for r in report['rows'] if r['kind'] == kind and r['candidate'] == name)), None)
        for kind in kinds}
    write_json(output/'report.json', report)
