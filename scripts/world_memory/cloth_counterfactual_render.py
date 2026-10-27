"""Exact paired observations and material visibility for matched-fold GT."""
from pathlib import Path
import os
import numpy as np
from .core import read_json,write_json,sha256,code_version,runtime
from .cloth import _occluded_by_triangles
from .natural import longest_run
from .sim import _project
from .visual_review import _h264,_tile


def render(input_path,output,ffmpeg):
    os.environ.setdefault('MUJOCO_GL','egl')
    import mujoco
    input_path,output=Path(input_path),Path(output);physics=read_json(input_path/'report.json')
    assert physics['status']=='completed_development_measurements'
    assert not (input_path/'INVALIDATION.json').exists()
    output.mkdir(parents=True,exist_ok=False)
    report=dict(status='running',source_report=str(input_path/'report.json'),source_report_sha256=sha256(input_path/'report.json'),
                code=code_version(),pairs=[],protocol='Development GT only, no learned model. Exact full current RGB matching, fixed material IDs, explicit mesh self-occlusion plus native geom rays; not depth-threshold visibility.',**runtime())
    write_json(output/'report.json',report)
    for pair in physics['pairs']:
        if pair['status']!='completed_GT_measurements':
            report['pairs'].append(dict(seed=pair['seed'],passed=False,error='Incomplete physics pair retained'));continue
        destination=output/f'seed{pair["seed"]}';destination.mkdir();worlds=[];proof=[]
        for variant in pair['variants']:
            folder=Path(variant['path']);assert sha256(folder/'trajectory.npz')==variant['trajectory_sha256'] and sha256(folder/'scene.xml')==variant['scene_sha256']
            with np.load(folder/'trajectory.npz') as a:trajectory={k:a[k].copy() for k in a.files}
            model=mujoco.MjModel.from_xml_path(str(folder/'scene.xml'));data=mujoco.MjData(model);renderer=mujoco.Renderer(model,128,128)
            option=mujoco.MjvOption();images=[];masks=[];visibility=[];self_hidden=[];maximum_delta=0.
            for frame in range(len(trajectory['qpos'])):
                data.qpos[:]=trajectory['qpos'][frame];data.qvel[:]=trajectory['qvel'][frame]
                data.mocap_pos[:]=trajectory['actions'][frame,:15].reshape(5,3);data.eq_active[:]=trajectory['eq_active'][frame]
                assert data.eq_active[trajectory['mesh_equality_ids']].all()
                mujoco.mj_forward(model,data);vertices=data.flexvert_xpos.copy();ids=trajectory['material_vertex_ids'];points=vertices[ids]
                delta=float(np.max(np.abs(vertices-trajectory['vertices'][frame])));maximum_delta=max(maximum_delta,delta);assert delta<=1e-12
                uv,depth=_project(model,data,points);np.testing.assert_allclose(uv,trajectory['uv'][frame],rtol=0,atol=1e-10)
                inside=(uv>=0).all(1)&(uv<128).all(1)&(depth>0)
                mesh_hidden=np.array([_occluded_by_triangles(data.cam_xpos[0],point,vertices,trajectory['triangles'],index) for point,index in zip(points,ids)])
                frame_images=[];frame_masks=[];frame_visibility=[]
                for board in [False,True]:
                    option.geomgroup[5]=int(board);renderer.update_scene(data,camera='view',scene_option=option);frame_images.append(renderer.render().copy())
                    renderer.enable_segmentation_rendering();renderer.update_scene(data,camera='view',scene_option=option);seg=renderer.render().copy();renderer.disable_segmentation_rendering()
                    frame_masks.append((seg[:,:,1]==mujoco.mjtObj.mjOBJ_FLEX)&(seg[:,:,0]==0))
                    geomgroup=np.ones(6,np.uint8);geomgroup[5]=int(board);visible=[]
                    for point,valid,hidden in zip(points,inside,mesh_hidden):
                        ray=point-data.cam_xpos[0];length=float(np.linalg.norm(ray));geomid=np.zeros(1,np.int32)
                        first=mujoco.mj_ray(model,data,data.cam_xpos[0],ray/length,geomgroup,1,-1,geomid)
                        visible.append(bool(valid and not hidden and not (first>=0 and first<length-.0005)))
                    frame_visibility.append(visible)
                images.append(frame_images);masks.append(frame_masks);visibility.append(frame_visibility);self_hidden.append(mesh_hidden)
            renderer.close();arrays=dict(rgb=np.asarray(images),object_masks=np.asarray(masks),point_visible=np.asarray(visibility),point_self_occluded=np.asarray(self_hidden),source_frame_ids=trajectory['source_frame_ids'])
            target=destination/(variant['variant']+'.npz');np.savez_compressed(target,**arrays)
            worlds.append((trajectory,arrays));proof.append(dict(variant=variant['variant'],source_sha256=variant['trajectory_sha256'],scene_sha256=variant['scene_sha256'],renders=str(target),renders_sha256=sha256(target),maximum_material_replay_delta=maximum_delta))
        (a,ar),(b,br)=worlds
        assert proof[0]['scene_sha256']==proof[1]['scene_sha256'];np.testing.assert_array_equal(a['actions'][75:],b['actions'][75:])
        np.testing.assert_array_equal(a['material_vertex_ids'],b['material_vertex_ids'])
        exact=(ar['rgb'][:,1]==br['rgb'][:,1]).all((1,2,3));pixel_differences=(ar['rgb'][:,1]!=br['rgb'][:,1]).any(-1).sum((1,2))
        geometry=a['covered_vertices'].all(1)&b['covered_vertices'].all(1)
        areas=[w['object_masks'].sum((2,3)) for w in [ar,br]]
        full=geometry&(areas[0][:,0]>=20)&(areas[1][:,0]>=20)&(areas[0][:,1]==0)&(areas[1][:,1]==0)
        first,stop=longest_run(full&exact)
        n=len(exact);return_masks=[]
        for t,w,area in [(a,ar,areas[0]),(b,br,areas[1])]:
            minimum=max(20,int(np.ceil(.5*np.median(area[:32,0]))))
            return_masks.append((~t['covered_vertices'].any(1))&(area[:,1]>=minimum)&(w['point_visible'][:,1].sum(1)>=3))
        rs,re=longest_run(return_masks[0]&return_masks[1]&(np.arange(n)>=stop))
        contrast=np.linalg.norm(a['xyz']-b['xyz'],axis=-1).mean(1)
        hidden=float(contrast[first:stop].mean()) if stop>first else 0.;reveal=float(contrast[rs:re].mean()) if re>rs else 0.
        ordering=[[float(t['vertices'][s:e,:36,2].mean()-t['vertices'][s:e,45:,2].mean()) if e>s else None for s,e in [(first,stop),(rs,re)]] for t in [a,b]]
        ordered=all(ordering[0][i] is not None and ordering[0][i]>.002 and ordering[1][i]<-.002 for i in range(2))
        passed=bool(pair['passed'] and first>=75 and stop-first>=10 and re-rs>=10 and geometry.any() and exact[geometry].all() and hidden>=.02 and reveal>=.02 and ordered)
        np.savez_compressed(destination/'paired_metrics.npz',current_RGB_exact=exact,different_current_pixels=pixel_differences,geometry_full=geometry,qualified_full=full,material_contrast_m=contrast,source_frame_ids=a['source_frame_ids'])
        def frames():
            for frame in range(n):
                panels=[_tile(w['rgb'][frame,view],f'{label} / f{frame}',f'current RGB diff: {pixel_differences[frame]} pixels') for label,w,view in [('A board-off',ar,0),('B board-off',br,0),('A board-on',ar,1),('B board-on',br,1)]]
                yield np.concatenate(panels,axis=1)
        video=_h264(destination/'comparison.mp4',frames(),Path(ffmpeg))
        result=dict(seed=pair['seed'],passed=passed,physics_pair_passed=pair['passed'],variants=proof,identical_post_release_actions=True,
                    geometry_full_frames=int(geometry.sum()),exact_RGB_on_all_geometry_full=bool(geometry.any() and exact[geometry].all()),
                    common_full_pixel_interval=[first,stop],common_valid_reappearance_interval=[rs,re],
                    hidden_mean_material_contrast_m=hidden,reappearance_mean_material_contrast_m=reveal,left_minus_right_height_order_m=ordering,
                    video=video,path=str(destination),paired_metrics_sha256=sha256(destination/'paired_metrics.npz'))
        write_json(destination/'result.json',result);report['pairs'].append(result);write_json(output/'report.json',report)
        print('MATCHED CLOTH RENDER',result,flush=True)
    report.update(status='completed_render_measurements',all_development_pairs_passed=all(p['passed'] for p in report['pairs']))
    write_json(output/'report.json',report)
