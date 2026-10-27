"""Render fixed natural-pilot states with/without the board; never step physics."""
from pathlib import Path
import os
import numpy as np
from .core import read_json,write_json,sha256,code_version,runtime
from .natural import longest_run
from .sim import _project
from .visual_review import _h264,_tile


def pixel_occlusion_fraction(clean_mask, occluded_mask):
    """No visible clean-reference pixels gives unknown, never full occlusion."""
    assert clean_mask.shape == occluded_mask.shape
    assert not (occluded_mask & ~clean_mask).any(), 'Board cannot add target pixels'
    denominator = int(clean_mask.sum())
    return 1-float(occluded_mask.sum()/denominator) if denominator else float('nan')


def render_pilot(input_path, output, ffmpeg):
    os.environ.setdefault('MUJOCO_GL', 'egl')
    import mujoco
    input_path, output = Path(input_path), Path(output)
    report = read_json(input_path/'report.json')
    assert report['status'] == 'completed_development_measurements'
    output.mkdir(parents=True, exist_ok=False)
    result = dict(status='running', source_report_sha256=sha256(input_path/'report.json'),
                  source_report=str(input_path/'report.json'), code=code_version(), rows=[],
                  protocol='Development-only exact state replay, no dynamics steps or model predictions. Full pixel occlusion>=99%; clear<=1%; partial between. Coverage denominator is clean-render object pixels. Fixed material IDs and offsets; depth visibility separate from box-ray coverage.', **runtime())
    write_json(output/'report.json', result)
    for row in report['rows']:
        kind, candidate, seed = row['kind'], row['candidate'], row['seed']
        source = input_path/kind/candidate/f'seed{seed}'
        assert sha256(source/'trajectory.npz') == row['trajectory_sha256']
        assert sha256(source/'scene.xml') == row['scene_sha256']
        model = mujoco.MjModel.from_xml_path(str(source/'scene.xml'))
        data = mujoco.MjData(model)
        renderer = mujoco.Renderer(model,128,128)
        target_geoms = [g for g in range(model.ngeom) if
                        (mujoco.mj_id2name(model,mujoco.mjtObj.mjOBJ_GEOM,g) or '').startswith('rope')]
        if kind == 'rigid':
            target_geoms = [mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_GEOM,n) for n in ['stem','cap']]
        option = mujoco.MjvOption()
        rgb, masks, vis, known, fractions = [], [], [], [], []
        maximum_delta = 0.
        with np.load(source/'trajectory.npz') as trajectory:
            for frame in range(160):
                data.qpos[:] = trajectory['qpos'][frame]
                data.qvel[:] = trajectory['qvel'][frame]
                data.mocap_pos[:] = trajectory['actions'][frame].reshape(2,3)
                mujoco.mj_forward(model,data)
                ids, offsets = trajectory['material_geom_ids'], trajectory['material_local_offsets']
                points = data.geom_xpos[ids]+np.einsum('nij,nj->ni',data.geom_xmat[ids].reshape(-1,3,3),offsets)
                delta = float(np.max(np.abs(points-trajectory['xyz'][frame])))
                maximum_delta = max(maximum_delta,delta)
                assert delta <= 1e-12, (kind,candidate,seed,frame,delta)
                uv, depth = _project(model,data,points)
                np.testing.assert_allclose(uv,trajectory['uv'][frame],rtol=0,atol=1e-10)
                images, segments, visible, certainty = [], [], [], []
                for board in [False,True]:
                    option.geomgroup[5] = int(board)
                    renderer.update_scene(data,camera='view',scene_option=option)
                    images.append(renderer.render().copy())
                    renderer.enable_depth_rendering();renderer.update_scene(data,camera='view',scene_option=option)
                    depth_image=renderer.render().copy();renderer.disable_depth_rendering()
                    renderer.enable_segmentation_rendering();renderer.update_scene(data,camera='view',scene_option=option)
                    seg=renderer.render().copy();renderer.disable_segmentation_rendering()
                    segments.append(np.isin(seg[:,:,0],target_geoms)&(seg[:,:,1]==mujoco.mjtObj.mjOBJ_GEOM))
                    inside=(uv>=0).all(1)&(uv<128).all(1)&(depth>0)
                    pixel=np.clip(np.rint(uv).astype(int),0,127)
                    difference=np.abs(depth_image[pixel[:,1],pixel[:,0]]-depth)
                    visible.append(inside&(difference<.006))
                    certainty.append((~inside)|(difference<.003)|(difference>.012))
                fractions.append(pixel_occlusion_fraction(segments[0],segments[1]))
                rgb.append(images);masks.append(segments);vis.append(visible);known.append(certainty)
        renderer.close()
        rgb=np.asarray(rgb);masks=np.asarray(masks);fractions=np.asarray(fractions)
        full=fractions>=.99;clear=fractions<=.01;first,stop=longest_run(full)
        reveal_start,reveal_stop=longest_run(clear&(np.arange(160)>=stop))
        prefix=bool(clear[:32].all())
        passed=bool(row['passed'] and prefix and first>=32 and stop-first>=10 and reveal_stop-reveal_start>=10)
        destination=output/kind/candidate/f'seed{seed}';destination.mkdir(parents=True)
        np.savez_compressed(destination/'renders.npz',rgb_clean=rgb[:,0],rgb_occluded=rgb[:,1],
                            object_mask_clean=masks[:,0],object_mask_occluded=masks[:,1],
                            point_visible=np.asarray(vis),point_visibility_known=np.asarray(known),
                            occluded_object_pixel_fraction=fractions,source_frame_ids=np.arange(160))
        def frames():
            for t in range(160):
                label='unknown: clean target absent' if not np.isfinite(fractions[t]) else 'full' if full[t] else 'clear' if clear[t] else 'partial'
                caption=label if not np.isfinite(fractions[t]) else f'{label}: {100*fractions[t]:.1f}% object pixels hidden'
                yield np.concatenate([_tile(rgb[t,0],f'GT clean / f{t}',f'{kind}, fixed physics state'),
                                      _tile(rgb[t,1],f'GT natural / f{t}',caption)],axis=1)
        video=_h264(destination/'comparison.mp4',frames(),Path(ffmpeg))
        item=dict(kind=kind,candidate=candidate,seed=seed,physics_query_gate_passed=row['passed'],
                  render_gate_passed=passed,prefix32_pixel_clear=prefix,
                  consecutive_full_pixel_interval=[first,stop],consecutive_clear_reappearance_interval=[reveal_start,reveal_stop],
                  maximum_material_replay_delta=maximum_delta,
                  full_pixel_frames=int(full.sum()),partial_pixel_frames=int((np.isfinite(fractions)&~(full|clear)).sum()),
                  undefined_pixel_frames=int((~np.isfinite(fractions)).sum()),
                  clear_pixel_frames=int(clear.sum()),point_ids=row['point_ids'],
                  source_trajectory_sha256=row['trajectory_sha256'],scene_sha256=row['scene_sha256'],
                  output=str(destination),renders_sha256=sha256(destination/'renders.npz'),video=video)
        write_json(destination/'result.json',item);result['rows'].append(item)
        write_json(output/'report.json',result)
        print('NATURAL RENDER',kind,candidate,seed,passed,flush=True)
    result['status']='completed_render_measurements'
    result['selected_candidates']={kind:next((name for name,_,_ in report['candidate_order']
        if len([r for r in result['rows'] if r['kind']==kind and r['candidate']==name])==3
        and all(r['render_gate_passed'] for r in result['rows'] if r['kind']==kind and r['candidate']==name)),None)
        for kind in ['rope','rigid']}
    write_json(output/'report.json',result)
