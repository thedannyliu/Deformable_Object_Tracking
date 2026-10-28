"""Legacy render-state alignment and eligibility reference QA.

No new simulation, model scoring or reference overwrite. Inverse integration is
privileged evaluator state reconstruction, never a model initialization/input.
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np

from .core import ROOT, code_version, read_json, runtime, sha256, write_json
from .natural_ray_audit import analytic_scene_hits, confusion, ray_labels


def render_qpos(model, qpos, qvel):
    """Undo the final implicitfast position integration; no physics step."""
    import mujoco
    if model.opt.integrator != mujoco.mjtIntegrator.mjINT_IMPLICITFAST:
        raise ValueError('Only the audited implicitfast legacy generator is supported')
    result = qpos.copy()
    mujoco.mj_integratePos(model, result, qvel, -model.opt.timestep)
    return result


def eligible_points(visible, known, length):
    """Original15-frame clean-visible eligibility, source frame32+L onward."""
    if visible.shape != known.shape or visible.shape != (200, 8) or not 0 <= length <= 40:
        raise ValueError('Expected original200-frame/8point reference and L<=40')
    return (visible[32+length:32+length+15] & known[32+length:32+length+15]).all(0)


def completion_counts(cases):
    """Count observed reference units without duplicating physical sources."""
    keys = [(case['kind'], case['seed']) for case in cases]
    if not keys or len(keys) != len(set(keys)):
        raise ValueError('Expected nonempty, unique kind/seed reference sources')
    if any(case['frames'] <= 0 or case['points'] <= 0 for case in cases):
        raise ValueError('Each reference source must have frames and points')
    return dict(cases_total=len(cases), frames_total=sum(case['frames'] for case in cases),
                native_and_independent_analytic_rays=sum(case['frames']*case['points'] for case in cases))


def select_reference_source(manifest, kind, seed, split):
    """Keep validation/held-out GT checks distinct, with unambiguous identity."""
    if split not in {'val', 'test'}:
        raise ValueError('Reference QA supports val or test only')
    selected = [s for s in manifest['sources']
                if s['kind'] == kind and s['split'] == split and s['seed'] == seed]
    if len(selected) != 1:
        raise ValueError(f'Expected exactly one {split} reference source: {kind}/{seed}')
    return selected[0]


def audit(config_path, output):
    import mujoco
    config_path, output = Path(config_path), Path(output)
    config = read_json(config_path)
    split = config.get('split', 'val')
    if split not in {'val', 'test'}:
        raise ValueError('Reference QA supports val or test only')
    if (not config['seeds'] or len(config['seeds']) != len(set(config['seeds']))
            or not config['cohorts']
            or len(config['cohorts']) != len({c['kind'] for c in config['cohorts']})):
        raise ValueError('Expected unique nonempty validation seeds and cohorts')
    if output.exists():
        raise FileExistsError(output)
    output.mkdir(parents=True)
    report = dict(status='running', role=f'legacy_{split}_reference_diagnostic_only', split=split, config=config,
                  config_sha256=sha256(config_path), code=code_version(), operator_sha256=sha256(__file__),
                  environment=dict(numpy=np.__version__, mujoco=mujoco.__version__), cases=[], **runtime())
    write_json(output/'report.json', report); rows = []
    for cohort in config['cohorts']:
        manifest_path = ROOT/cohort['manifest']; manifest = read_json(manifest_path)
        for seed in config['seeds']:
            source = select_reference_source(manifest, cohort['kind'], seed, split)
            folder = ROOT/source['output']
            meta = read_json(folder/'metadata.json')
            assert sha256(folder/'episode.npz') == meta['episode_sha256']
            assert sha256(folder/'scene.xml') == meta['scene_sha256']
            with np.load(folder/'episode.npz') as d:
                a = {k: d[k] for k in ['qpos', 'qvel', 'robot_actions', 'material_positions_3d',
                     'projected_points_2d', 'point_visible_clean', 'visibility_known',
                     'material_geom_ids', 'material_local_offsets', 'source_frame_ids', 'timestamps']}
            np.testing.assert_array_equal(a['source_frame_ids'], np.arange(200))
            np.testing.assert_allclose(a['timestamps'], np.arange(1, 201)*.1, rtol=0, atol=1e-12)
            assert len(meta['point_ids']) == 8 and len(set(meta['point_ids'])) == 8
            model = mujoco.MjModel.from_xml_path(str(folder/'scene.xml')); data = mujoco.MjData(model)
            assert model.opt.timestep == .005
            ids = a['material_geom_ids']; offsets = a['material_local_offsets']
            records = {key: [] for key in ['post_qpos_max_xyz_delta_m', 'aligned_max_xyz_delta_m',
                       'aligned_max_uv_delta_px', 'ray_gap_m', 'ray_first_geom_id', 'inside', 'native_analytic_delta_m']}
            id_ties = 0
            for frame in range(200):
                data.qpos[:] = a['qpos'][frame]; data.qvel[:] = a['qvel'][frame]
                data.mocap_pos[:] = a['robot_actions'][frame].reshape(2, 3)
                mujoco.mj_forward(model, data)
                def points():
                    return data.geom_xpos[ids]+np.matmul(data.geom_xmat[ids].reshape(-1, 3, 3), offsets[:, :, None])[:, :, 0]
                post_error = float(np.abs(points()-a['material_positions_3d'][frame]).max())
                data.qpos[:] = render_qpos(model, a['qpos'][frame], a['qvel'][frame])
                mujoco.mj_forward(model, data); xyz = points()
                aligned_error = float(np.abs(xyz-a['material_positions_3d'][frame]).max())
                assert aligned_error <= config['maximum_aligned_xyz_delta_m'], (source, frame, aligned_error)
                camera = data.cam_xpos[0]; rotation = data.cam_xmat[0].reshape(3, 3)
                local = (xyz-camera)@rotation; depth = -local[:, 2]
                focal = 64/np.tan(np.deg2rad(model.cam_fovy[0])/2)
                uv = np.c_[63.5+focal*local[:, 0]/depth, 63.5-focal*local[:, 1]/depth]
                uv_error = float(np.abs(uv-a['projected_points_2d'][frame]).max())
                assert uv_error <= 1e-10
                inside = (uv >= 0).all(1) & (uv < 128).all(1) & (depth > 0)
                lengths = np.linalg.norm(xyz-camera, axis=1); directions = (xyz-camera)/lengths[:, None]
                native = []; native_ids = []; groups = np.ones(6, dtype=np.uint8)
                for direction in directions:
                    geom = np.full(1, -1, dtype=np.int32)
                    distance = mujoco.mj_ray(model, data, camera, direction, groups, 1, -1, geom)
                    assert distance >= 0
                    native.append(distance); native_ids.append(int(geom[0]))
                native = np.asarray(native); native_ids = np.asarray(native_ids)
                analytic, analytic_ids = analytic_scene_hits(model, data, camera, directions, groups)
                delta = np.abs(native-analytic); assert delta.max() <= config['maximum_intersection_delta_m']
                id_ties += int((native_ids != analytic_ids).sum())
                for key, value in dict(post_qpos_max_xyz_delta_m=post_error, aligned_max_xyz_delta_m=aligned_error,
                    aligned_max_uv_delta_px=uv_error, ray_gap_m=lengths-native,
                    ray_first_geom_id=native_ids, inside=inside, native_analytic_delta_m=delta).items():records[key].append(value)
            arrays = {key: np.asarray(value) for key, value in records.items()}
            visible, known = ray_labels(arrays['ray_gap_m'], arrays['inside'], config['endpoint_tolerance_m'])
            assert known.all(); arrays.update(ray_visible=visible, ray_known=known, source_frame_ids=a['source_frame_ids'])
            slug = f"{cohort['kind']}_seed{seed}"; np.savez_compressed(output/(slug+'.npz'), **arrays)
            eligibility = []
            for length in config['lengths']:
                old = eligible_points(a['point_visible_clean'], a['visibility_known'], length)
                new = eligible_points(visible, known, length)
                row = dict(kind=cohort['kind'], seed=seed, regime=source['regime'], length=length,
                    original_eligible_points=int(old.sum()), ray_eligible_points=int(new.sum()),
                    added_points=int((~old & new).sum()), removed_points=int((old & ~new).sum()),
                    original_eligible_point_indices=','.join(map(str, np.flatnonzero(old))),
                    ray_eligible_point_indices=','.join(map(str, np.flatnonzero(new))))
                rows.append(row); eligibility.append(row)
            scope = slice(32, 96); mask = arrays['inside'][scope]
            case = dict(kind=cohort['kind'], seed=seed, regime=source['regime'], source=str(folder),
                frames=len(a['source_frame_ids']), points=len(meta['point_ids']),
                manifest_sha256=sha256(manifest_path), episode_sha256=meta['episode_sha256'], scene_sha256=meta['scene_sha256'],
                metadata_sha256=sha256(folder/'metadata.json'), point_ids=meta['point_ids'],
                maximum_post_qpos_xyz_delta_m=float(arrays['post_qpos_max_xyz_delta_m'].max()),
                maximum_aligned_xyz_delta_m=float(arrays['aligned_max_xyz_delta_m'].max()),
                maximum_aligned_uv_delta_px=float(arrays['aligned_max_uv_delta_px'].max()),
                render_geometry_time_offset_vs_saved_qpos_s=-float(model.opt.timestep),
                maximum_native_analytic_distance_delta_m=float(arrays['native_analytic_delta_m'].max()),
                native_analytic_different_id_equal_distance_count=id_ties,
                evaluated32_95_all_inside_confusion=confusion(a['point_visible_clean'][scope], visible[scope], mask),
                evaluated32_95_old_known_confusion=confusion(a['point_visible_clean'][scope], visible[scope], mask & a['visibility_known'][scope]),
                evaluated32_95_old_ambiguous=int((mask & ~a['visibility_known'][scope]).sum()),
                eligibility=eligibility, arrays_path=str(output/(slug+'.npz')), arrays_sha256=sha256(output/(slug+'.npz')))
            report['cases'].append(case); write_json(output/'report.json', report)
            print('LEGACY REFERENCE', cohort['kind'], seed, 'post/aligned', case['maximum_post_qpos_xyz_delta_m'], case['maximum_aligned_xyz_delta_m'],
                  'L18', next(row for row in eligibility if row['length'] == 18), flush=True)
    with (output/'eligibility.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator='\n'); writer.writeheader(); writer.writerows(rows)
    report.update(status=('passed_development_alignment_and_visibility_diagnostic' if split == 'val'
                          else 'passed_test_alignment_and_visibility_diagnostic'),
        **completion_counts(report['cases']), eligibility_csv_sha256=sha256(output/'eligibility.csv'),
        scope=f"{len(report['cases'])} {split} sources only; each200frames exact render-state geometry, fixed IDs. "
              'Inverse-position integration is privileged evaluator reconstruction only. No reference/timestamps overwrite, '
              'model performance claims, model rescoring or training.')
    write_json(output/'report.json', report)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--config', required=True); parser.add_argument('--output', required=True)
    args = parser.parse_args(); audit(args.config, args.output)
