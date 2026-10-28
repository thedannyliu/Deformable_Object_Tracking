"""Saved-state continuous-ray versus raster-depth diagnostic; GT stays immutable."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np

from .core import ROOT, code_version, read_json, runtime, sha256, write_json


def primitive_hits(kind, origins, directions, size):
    """Independent local-space analytic primitive intersections, unit rays.

    Returns nonnegative first surface distances, infinity for a miss. Capsule
    axis is local z; size[0] is radius and size[1] segment half-length.
    """
    o, d, size = np.asarray(origins, float), np.asarray(directions, float), np.asarray(size, float)
    if o.shape != d.shape or o.ndim != 2 or o.shape[1] != 3:
        raise ValueError('Expected [ray,xyz] origins and directions')
    if not np.isfinite(o).all() or not np.isfinite(d).all() or not np.allclose(np.linalg.norm(d, axis=1), 1, atol=1e-12, rtol=0):
        raise ValueError('Finite unit rays required')
    out = np.full(len(o), np.inf)
    if kind == 'plane':
        t = np.divide(-o[:, 2], d[:, 2], out=out.copy(), where=np.abs(d[:, 2]) > 1e-14)
        return np.where(t >= 0, t, np.inf)
    if kind == 'box':
        parallel = np.abs(d) < 1e-14
        outside = np.any(parallel & (np.abs(o) > size), axis=1)
        lo = np.divide(-size-o, d, out=np.zeros_like(o), where=~parallel)
        hi = np.divide(size-o, d, out=np.zeros_like(o), where=~parallel)
        near = np.where(parallel, -np.inf, np.minimum(lo, hi)).max(1)
        far = np.where(parallel, np.inf, np.maximum(lo, hi)).min(1)
        candidate = np.where(near >= 0, near, far)
        return np.where((~outside) & (near <= far) & (candidate >= 0), candidate, np.inf)
    if kind == 'sphere':
        bb = 2*(o*d).sum(1); cc = (o**2).sum(1)-size[0]**2
        disc = bb**2-4*cc
        for sign in [-1, 1]:
            t = (-bb+sign*np.sqrt(np.maximum(disc, 0)))/2
            out = np.minimum(out, np.where((disc >= 0) & (t >= 0), t, np.inf))
        return out
    if kind not in ['capsule', 'cylinder']:
        raise ValueError(f'Unsupported primitive {kind}')
    radius, half = size[:2]
    aa = (d[:, :2]**2).sum(1); bb = 2*(o[:, :2]*d[:, :2]).sum(1)
    cc = (o[:, :2]**2).sum(1)-radius**2
    disc = bb**2-4*aa*cc
    for sign in [-1, 1]:
        t = np.divide(-bb+sign*np.sqrt(np.maximum(disc, 0)), 2*aa,
                      out=np.full(len(o), np.inf), where=aa > 1e-20)
        # Avoid inf*0 in the parallel-axis case.
        z = o[:, 2]+np.where(np.isfinite(t), t, 0)*d[:, 2]
        valid = (aa > 1e-20) & (disc >= 0) & (t >= 0) & (np.abs(z) <= half+1e-12)
        out = np.minimum(out, np.where(valid, t, np.inf))
    if kind == 'cylinder':
        for end in [-1, 1]:
            t = np.divide(end*half-o[:, 2], d[:, 2], out=np.full(len(o), np.inf),
                          where=np.abs(d[:, 2]) > 1e-14)
            xy = o[:, :2]+np.where(np.isfinite(t), t, 0)[:, None]*d[:, :2]
            valid = (np.abs(d[:, 2]) > 1e-14) & (t >= 0) & ((xy**2).sum(1) <= radius**2+1e-14)
            out = np.minimum(out, np.where(valid, t, np.inf))
        return out
    for end in [-1, 1]:
        offset = o.copy(); offset[:, 2] -= end*half
        bb = 2*(offset*d).sum(1); cc = (offset**2).sum(1)-radius**2
        disc = bb**2-4*cc
        for sign in [-1, 1]:
            t = (-bb+sign*np.sqrt(np.maximum(disc, 0)))/2
            z = o[:, 2]+t*d[:, 2]
            valid = (disc >= 0) & (t >= 0) & (end*z >= half-1e-12)
            out = np.minimum(out, np.where(valid, t, np.inf))
    return out


def analytic_scene_hits(model, data, camera, directions, groups):
    import mujoco
    kinds = {int(mujoco.mjtGeom.mjGEOM_PLANE): 'plane', int(mujoco.mjtGeom.mjGEOM_BOX): 'box',
             int(mujoco.mjtGeom.mjGEOM_CAPSULE): 'capsule', int(mujoco.mjtGeom.mjGEOM_SPHERE): 'sphere',
             int(mujoco.mjtGeom.mjGEOM_CYLINDER): 'cylinder'}
    best = np.full(len(directions), np.inf); indices = np.full(len(directions), -1, dtype=np.int32)
    for geom in range(model.ngeom):
        if not groups[model.geom_group[geom]] or model.geom_rgba[geom, 3] == 0:
            continue
        kind = kinds[int(model.geom_type[geom])]
        rotation = data.geom_xmat[geom].reshape(3, 3)
        origins = np.broadcast_to((camera-data.geom_xpos[geom])@rotation, directions.shape)
        distances = primitive_hits(kind, origins, directions@rotation, model.geom_size[geom])
        better = distances < best
        best[better] = distances[better]; indices[better] = geom
    return best, indices


def ray_labels(gap, inside, tolerance):
    """Gap = target distance - first-hit distance; positive means blocked."""
    finite = np.isfinite(gap)
    known = (~inside) | (finite & (gap >= -tolerance))
    visible = inside & finite & (np.abs(gap) <= tolerance)
    return visible, known


def _interval(flags):
    delta = np.diff(np.r_[False, flags, False].astype(int))
    starts, stops = np.flatnonzero(delta == 1), np.flatnonzero(delta == -1)
    if not len(starts):
        return [0, 0]
    best = int(np.argmax(stops-starts))
    return [int(starts[best]), int(stops[best])]


def confusion(old_visible, ray_visible, eligible):
    return {f'old_{old}_ray_{ray}': int((eligible & (old_visible == old) & (ray_visible == ray)).sum())
            for old in [False, True] for ray in [False, True]}


def audit(config_path, output):
    import mujoco
    config_path, output = Path(config_path), Path(output)
    config = read_json(config_path)
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    proof = dict(status='running', role='posthoc_development_geometry_diagnostic_no_reference_change',
                 config=config, config_sha256=sha256(config_path), operator_sha256=sha256(__file__),
                 code=code_version(), environment=dict(mujoco=mujoco.__version__, numpy=np.__version__),
                 cases=[], **runtime())
    write_json(output/'report.json', proof)
    frame_rows = []
    for selection in config['cohorts']:
        path = ROOT/selection['input']; report = read_json(path/'report.json')
        assert report['status'] == 'completed_render_measurements'
        physics_path = ROOT/report['source_report']; physics = read_json(physics_path)
        assert sha256(physics_path) == report['source_report_sha256']
        rows = [r for r in report['rows'] if r['kind'] == selection['kind'] and r['candidate'] == selection['candidate']]
        assert [r['seed'] for r in rows] == config['seeds']
        for row in rows:
            source = physics_path.parent/row['kind']/row['candidate']/f"seed{row['seed']}"
            images_path = ROOT/row['output']/'renders.npz'
            paths = [(source/'trajectory.npz', row['source_trajectory_sha256']),
                     (source/'scene.xml', row['scene_sha256']), (images_path, row['renders_sha256'])]
            for p, digest in paths:
                assert sha256(p) == digest, p
            with np.load(source/'trajectory.npz') as d:
                state = {k: d[k] for k in ['qpos', 'qvel', 'actions', 'xyz', 'uv', 'material_geom_ids',
                         'material_local_offsets', 'source_frame_ids']}
            with np.load(images_path) as d:
                saved = {k: d[k] for k in ['point_visible', 'point_visibility_known', 'sampled_render_depth',
                         'point_camera_depth', 'object_mask_clean', 'occluded_object_pixel_fraction', 'source_frame_ids']}
            np.testing.assert_array_equal(state['source_frame_ids'], np.arange(160))
            np.testing.assert_array_equal(saved['source_frame_ids'], state['source_frame_ids'])
            model = mujoco.MjModel.from_xml_path(str(source/'scene.xml')); data = mujoco.MjData(model)
            names = [mujoco.mj_id2name(model, mujoco.mjtObj.mjOBJ_GEOM, i) for i in range(model.ngeom)]
            ids = state['material_geom_ids']; offsets = state['material_local_offsets']
            assert len(ids) == 8 and all(name is not None for name in names)
            geometry = [dict(id=i, name=names[i], type=int(model.geom_type[i]),
                        group=int(model.geom_group[i]), size=model.geom_size[i].tolist()) for i in range(model.ngeom)]
            target_geoms = [i for i, name in enumerate(names) if name.startswith('rope') or name in ['stem', 'cap']]
            results = {key: [] for key in ['first_hit_distance_m', 'first_hit_geom_id', 'pixel_hit_distance_m',
                       'pixel_hit_geom_id', 'pixel_ray_camera_depth_m', 'ray_gap_m', 'native_analytic_delta_m',
                       'inside', 'rounded_pixel', 'endpoint_distance_m']}
            max_xyz = 0.; max_uv = 0.; id_ties = 0
            for frame in range(160):
                data.qpos[:] = state['qpos'][frame]; data.qvel[:] = state['qvel'][frame]
                data.mocap_pos[:] = state['actions'][frame].reshape(2, 3)
                mujoco.mj_forward(model, data)
                xyz = data.geom_xpos[ids]+np.matmul(data.geom_xmat[ids].reshape(-1, 3, 3), offsets[:, :, None])[:, :, 0]
                delta = float(np.abs(xyz-state['xyz'][frame]).max()); assert delta <= 1e-12; max_xyz = max(max_xyz, delta)
                camera = data.cam_xpos[0]; rotation = data.cam_xmat[0].reshape(3, 3)
                local = (xyz-camera)@rotation; depth = -local[:, 2]
                focal = 64/np.tan(np.deg2rad(model.cam_fovy[0])/2)
                uv = np.c_[63.5+focal*local[:, 0]/depth, 63.5-focal*local[:, 1]/depth]
                delta = float(np.abs(uv-state['uv'][frame]).max()); assert delta <= 1e-10; max_uv = max(max_uv, delta)
                np.testing.assert_allclose(depth, saved['point_camera_depth'][frame], rtol=0, atol=1e-12)
                inside = (uv >= 0).all(1) & (uv < 128).all(1) & (depth > 0)
                pixel = np.clip(np.rint(uv).astype(int), 0, 127)
                point_distance = np.linalg.norm(xyz-camera, axis=1)
                exact_directions = (xyz-camera)/point_distance[:, None]
                pixel_local = np.c_[(pixel[:, 0]-63.5)/focal, -(pixel[:, 1]-63.5)/focal, -np.ones(8)]
                pixel_local /= np.linalg.norm(pixel_local, axis=1)[:, None]
                directions = np.r_[exact_directions, pixel_local@rotation.T]
                distances = []; hit_ids = []; differences = []
                for board in [0, 1]:
                    groups = np.ones(6, dtype=np.uint8); groups[5] = board
                    native = []; native_ids = []
                    for direction in directions:
                        geomid = np.full(1, -1, dtype=np.int32)
                        distance = mujoco.mj_ray(model, data, camera, direction, groups, 1, -1, geomid)
                        native.append(distance if distance >= 0 else np.inf); native_ids.append(int(geomid[0]))
                    native = np.asarray(native); native_ids = np.asarray(native_ids)
                    analytic, analytic_ids = analytic_scene_hits(model, data, camera, directions, groups)
                    assert np.isfinite(native).all() and np.isfinite(analytic).all()
                    errors = np.abs(native-analytic)
                    assert errors.max() <= config['maximum_intersection_delta_m'], (row['kind'], row['seed'], frame, board, errors.max())
                    id_ties += int((native_ids != analytic_ids).sum())
                    distances.append(native); hit_ids.append(native_ids); differences.append(errors)
                distances, hit_ids = np.asarray(distances), np.asarray(hit_ids)
                results['first_hit_distance_m'].append(distances[:, :8]); results['first_hit_geom_id'].append(hit_ids[:, :8])
                results['pixel_hit_distance_m'].append(distances[:, 8:]); results['pixel_hit_geom_id'].append(hit_ids[:, 8:])
                results['pixel_ray_camera_depth_m'].append(distances[:, 8:] * (-pixel_local[None, :, 2]))
                results['ray_gap_m'].append(point_distance[None]-distances[:, :8])
                results['native_analytic_delta_m'].append(differences)
                results['inside'].append(inside); results['rounded_pixel'].append(pixel)
                results['endpoint_distance_m'].append(point_distance)
            arrays = {key: np.asarray(value) for key, value in results.items()}
            inside = np.broadcast_to(arrays['inside'][:, None], (160, 2, 8))
            difference = np.abs(saved['sampled_render_depth']-saved['point_camera_depth'][:, None])
            old_visible = inside & (difference < .006)
            old_known = (~inside) | (difference < .003) | (difference > .012)
            np.testing.assert_array_equal(old_visible, saved['point_visible'])
            np.testing.assert_array_equal(old_known, saved['point_visibility_known'])
            ray_visible, ray_known = ray_labels(arrays['ray_gap_m'], inside, config['endpoint_tolerance_m'])
            alternate_visible, _ = ray_labels(arrays['ray_gap_m'], inside, config['sensitivity_endpoint_tolerance_m'])
            assert ray_known.all(), 'Unexpected target before first surface; inspect preserved state'
            arrays.update(ray_visible=ray_visible, ray_known=ray_known, alternate_ray_visible=alternate_visible,
                          source_frame_ids=state['source_frame_ids'])
            slug = f"{row['kind']}_seed{row['seed']}"
            np.savez_compressed(output/(slug+'.npz'), **arrays)
            views = []
            return_masks = {}
            reference_area = saved['object_mask_clean'].sum((1, 2))
            first, stop = row['consecutive_full_pixel_interval']
            for board in [0, 1]:
                eligible = inside[:, board]
                false_hidden = eligible & old_known[:, board] & (~old_visible[:, board]) & ray_visible[:, board]
                pixel_target = np.isin(arrays['pixel_hit_geom_id'][:, board], target_geoms)
                pixel_delta = np.abs(saved['sampled_render_depth'][:, board]-arrays['pixel_ray_camera_depth_m'][:, board])
                counts = (ray_visible[:, board] & ray_known[:, board]).sum(1)
                old_counts = (old_visible[:, board] & old_known[:, board]).sum(1)
                returned = ((saved['occluded_object_pixel_fraction'] <= .01) & (reference_area >= row['minimum_return_pixels'])
                            & (counts >= row['minimum_visible_known_points']) & (np.arange(160) >= stop))
                return_masks[board] = _interval(returned)
                views.append(dict(board=board, all_inside_confusion=confusion(old_visible[:, board], ray_visible[:, board], eligible),
                    old_known_inside_confusion=confusion(old_visible[:, board], ray_visible[:, board], eligible & old_known[:, board]),
                    old_ambiguous_inside=int((eligible & ~old_known[:, board]).sum()),
                    known_false_hidden_pixel_hits_non_target=int((false_hidden & ~pixel_target).sum()),
                    known_false_hidden_pixel_hits_target=int((false_hidden & pixel_target).sum()),
                    endpoint_tolerance_changed_labels=int((ray_visible[:, board] != alternate_visible[:, board]).sum()),
                    pixel_ray_vs_saved_raster_depth_mean_absolute_m=float(pixel_delta.mean()),
                    pixel_ray_vs_saved_raster_depth_max_absolute_m=float(pixel_delta.max()),
                    alternate_return_interval_DIAGNOSTIC_ONLY=return_masks[board]))
                for frame in range(160):
                    frame_rows.append(dict(kind=row['kind'], seed=row['seed'], board=board, frame=frame,
                        old_known_visible_points=int(old_counts[frame]), ray_visible_points=int(counts[frame]),
                        old_ambiguous_points=int((eligible[frame] & ~old_known[frame, board]).sum()),
                        old_known_disagreements=int((eligible[frame] & old_known[frame, board] & (old_visible[frame, board] != ray_visible[frame, board])).sum()),
                        reference_pixels=int(reference_area[frame]), minimum_return_pixels=row['minimum_return_pixels'],
                        fraction=float(saved['occluded_object_pixel_fraction'][frame]),
                        inside_points=int(eligible[frame].sum())))
            original_return = row['consecutive_clear_reappearance_interval']
            boundary = original_return[1]
            details = []
            if 0 < boundary < 160:
                for point in range(8):
                    geom = int(arrays['first_hit_geom_id'][boundary, 1, point])
                    pixel_geom = int(arrays['pixel_hit_geom_id'][boundary, 1, point])
                    details.append(dict(frame=boundary, point_id=row['point_ids'][point],
                        uv=state['uv'][boundary, point].tolist(), rounded_pixel=arrays['rounded_pixel'][boundary, point].tolist(),
                        old_visible=bool(old_visible[boundary, 1, point]), old_known=bool(old_known[boundary, 1, point]),
                        ray_visible=bool(ray_visible[boundary, 1, point]), ray_gap_m=float(arrays['ray_gap_m'][boundary, 1, point]),
                        ray_first_geom=names[geom], pixel_first_geom=names[pixel_geom],
                        saved_depth_m=float(saved['sampled_render_depth'][boundary, 1, point]),
                        point_camera_depth_m=float(saved['point_camera_depth'][boundary, point]),
                        pixel_analytic_depth_m=float(arrays['pixel_ray_camera_depth_m'][boundary, 1, point])))
            case = dict(kind=row['kind'], seed=row['seed'], candidate=row['candidate'], point_ids=row['point_ids'],
                        source_report_sha256=sha256(path/'report.json'), source_paths_and_hashes=[dict(path=str(p), sha256=h) for p, h in paths],
                        original_render_gate_passed=row['render_gate_passed'], original_full_interval=[first, stop],
                        original_return_interval=original_return, geometry=geometry, views=views, original_return_boundary_points=details,
                        maximum_material_xyz_delta_m=max_xyz, maximum_uv_delta_px=max_uv,
                        maximum_native_analytic_distance_delta_m=float(arrays['native_analytic_delta_m'].max()),
                        native_analytic_different_id_equal_distance_count=id_ties,
                        diagnostic_arrays=str(output/(slug+'.npz')), diagnostic_arrays_sha256=sha256(output/(slug+'.npz')))
            proof['cases'].append(case); write_json(output/'report.json', proof)
            print('RAY AUDIT', row['kind'], row['seed'], views[1], flush=True)
    with (output/'frames.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(frame_rows[0]), lineterminator='\n'); writer.writeheader(); writer.writerows(frame_rows)
    proof.update(status='passed_independent_analytic_ray_diagnostic', exact_and_pixel_native_rays=6*160*2*16,
                 frames_csv_sha256=sha256(output/'frames.csv'),
                 scope='Saved states only. Continuous material rays and rounded-pixel depth measure different quantities. No reference/gate update, model inference, new simulation or memory claim.')
    write_json(output/'report.json', proof)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--config', required=True); parser.add_argument('--output', required=True)
    args = parser.parse_args(); audit(args.config, args.output)
