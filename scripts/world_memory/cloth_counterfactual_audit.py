"""Independent CPU state/visibility/RGB readback for the matched-fold GT scenes."""
from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from .core import read_json, sha256, write_json


def box_hits(camera, points, center, half):
    direction=points-camera
    with np.errstate(divide='ignore',invalid='ignore'):
        lo=(center-half-camera)/direction;hi=(center+half-camera)/direction
    parallel=np.abs(direction)<1e-12
    outside=parallel&((camera<center-half)|(camera>center+half))
    near=np.where(parallel,-np.inf,np.minimum(lo,hi)).max(-1)
    far=np.where(parallel,np.inf,np.maximum(lo,hi)).min(-1)
    return (~outside.any(-1))&(np.maximum(near,0)<=np.minimum(far,1))&(far>0)&(near<1)


def triangle_hidden(camera, points, vertices, triangles, point_ids):
    """Plane intersection + Gram-matrix barycentrics, independent of primary Moller test."""
    a=vertices[triangles[:,0]];e=vertices[triangles[:,1]]-a;f=vertices[triangles[:,2]]-a
    normals=np.cross(e,f);rays=points-camera;length=np.linalg.norm(rays,axis=1);direction=rays/length[:,None]
    denominator=direction@normals.T
    numerator=np.einsum('ij,ij->i',a-camera,normals)
    t=np.divide(numerator[None],denominator,out=np.zeros_like(denominator),where=np.abs(denominator)>1e-10)
    w=camera+direction[:,None]*t[:,:,None]-a
    ee=np.einsum('ij,ij->i',e,e);ef=np.einsum('ij,ij->i',e,f);ff=np.einsum('ij,ij->i',f,f)
    we=np.einsum('pij,ij->pi',w,e);wf=np.einsum('pij,ij->pi',w,f);det=ee*ff-ef*ef
    u=np.divide(ff*we-ef*wf,det,out=np.zeros_like(t),where=np.abs(det)>1e-24)
    v=np.divide(ee*wf-ef*we,det,out=np.zeros_like(t),where=np.abs(det)>1e-24)
    incident=(triangles[None]==np.asarray(point_ids)[:,None,None]).any(-1)
    hits=(np.abs(denominator)>1e-10)&(np.abs(det)>1e-24)&(~incident)&(u>=-1e-8)&(v>=-1e-8)&(u+v<=1+1e-8)&(t>1e-6)&(t<length[:,None]-.0005)
    return hits.any(1)


def longest(values):
    changes=np.diff(np.r_[False,values,False].astype(int));starts=np.flatnonzero(changes==1);ends=np.flatnonzero(changes==-1)
    if not len(starts):return [0,0]
    best=int(np.argmax(ends-starts));return [int(starts[best]),int(ends[best])]


def audit(input_path, output):
    import mujoco
    input_path=Path(input_path);output=Path(output);assert not output.exists()
    report=read_json(input_path/'report.json');physics_path=Path(report['source_report'])
    assert report['status']=='completed_render_measurements' and sha256(physics_path)==report['source_report_sha256']
    physics=read_json(physics_path);assert len(report['pairs'])==len(physics['pairs'])==3
    cases=[];max_vertex_delta=0.;max_uv_delta=0.;max_strain_delta=0.;visibility_labels=0;self_labels=0;coverage_labels=0
    for rendered,physical in zip(report['pairs'],physics['pairs']):
        assert rendered['seed']==physical['seed'] and physical['passed'] and rendered['passed']
        worlds=[]
        for render_variant,variant in zip(rendered['variants'],physical['variants']):
            folder=Path(variant['path']);assert sha256(folder/'trajectory.npz')==variant['trajectory_sha256']
            assert sha256(folder/'scene.xml')==variant['scene_sha256'];assert not (folder/'INVALIDATION.json').exists()
            assert sha256(render_variant['renders'])==render_variant['renders_sha256']
            with np.load(folder/'trajectory.npz') as d:state={k:d[k].copy() for k in d.files}
            with np.load(render_variant['renders']) as d:images={k:d[k].copy() for k in d.files}
            n=len(state['qpos']);ids=state['material_vertex_ids'];assert ids.tolist()==[18,22,26,36,40,54,58,62]
            np.testing.assert_array_equal(state['source_frame_ids'],np.arange(n));np.testing.assert_array_equal(images['source_frame_ids'],np.arange(n))
            model=mujoco.MjModel.from_xml_path(str(folder/'scene.xml'));data=mujoco.MjData(model)
            assert np.array_equal(model.flex_elem.reshape(-1,3),state['triangles'])
            np.testing.assert_array_equal(model.flex_edge,state['material_edges'])
            np.testing.assert_array_equal(model.flexedge_length0,state['rest_edge_lengths'])
            grasps=np.array([mujoco.mj_name2id(model,mujoco.mjtObj.mjOBJ_EQUALITY,f'grasp{i}') for i in range(4)])
            mesh=np.flatnonzero(model.eq_type==mujoco.mjtEq.mjEQ_FLEX)
            assert len(mesh)==1 and len(set(grasps))==4
            assert state['eq_active'][:,mesh].all() and state['eq_active'][:75,grasps].all() and not state['eq_active'][75:,grasps].any()
            strains=np.abs(np.linalg.norm(state['vertices'][:,state['material_edges'][:,0]]-state['vertices'][:,state['material_edges'][:,1]],axis=-1)/state['rest_edge_lengths']-1).max(1)
            delta=float(np.max(np.abs(strains-state['maximum_edge_relative_error'])));max_strain_delta=max(max_strain_delta,delta);assert delta<1e-12 and strains.max()<=.05
            for frame in range(n):
                data.qpos[:]=state['qpos'][frame];data.qvel[:]=state['qvel'][frame]
                data.mocap_pos[:]=state['actions'][frame,:15].reshape(5,3);data.eq_active[:]=state['eq_active'][frame]
                mujoco.mj_forward(model,data);vertices=data.flexvert_xpos.copy();points=vertices[ids]
                delta=float(np.max(np.abs(vertices-state['vertices'][frame])));max_vertex_delta=max(max_vertex_delta,delta);assert delta<1e-12
                np.testing.assert_allclose(points,state['xyz'][frame],rtol=0,atol=1e-12)
                local=data.cam_xmat[0].reshape(3,3).T@(points-data.cam_xpos[0]).T;depth=-local[2]
                focal=64/np.tan(np.deg2rad(model.cam_fovy[0])/2);uv=np.c_[focal*local[0]/depth+63.5,-focal*local[1]/depth+63.5]
                delta=float(np.max(np.abs(uv-state['uv'][frame])));max_uv_delta=max(max_uv_delta,delta);assert delta<1e-10
                inside=((uv>=0)&(uv<128)).all(1)&(depth>0)
                covered=box_hits(data.cam_xpos[0],vertices,state['board_center'],state['board_half'])
                np.testing.assert_array_equal(covered,state['covered_vertices'][frame]);coverage_labels+=len(covered)
                hidden=triangle_hidden(data.cam_xpos[0],points,vertices,state['triangles'],ids)
                np.testing.assert_array_equal(hidden,images['point_self_occluded'][frame]);self_labels+=len(ids)
                for board in [0,1]:
                    geomgroup=np.ones(6,np.uint8);geomgroup[5]=board;visible=[]
                    for point,valid,self_hidden in zip(points,inside,hidden):
                        ray=point-data.cam_xpos[0];length=np.linalg.norm(ray)
                        distance=mujoco.mj_ray(model,data,data.cam_xpos[0],ray/length,geomgroup,1,-1,np.zeros(1,np.int32))
                        visible.append(bool(valid and not self_hidden and not (0<=distance<length-.0005)))
                    np.testing.assert_array_equal(visible,images['point_visible'][frame,board]);visibility_labels+=len(ids)
            worlds.append((state,images))
        (a,ar),(b,br)=worlds
        for key in ['initial_qpos','initial_qvel','material_vertex_ids','triangles']:
            np.testing.assert_array_equal(a[key],b[key])
        np.testing.assert_array_equal(a['actions'][75:],b['actions'][75:]);np.testing.assert_array_equal(a['eq_active'],b['eq_active'])
        assert physical['variants'][0]['scene_sha256']==physical['variants'][1]['scene_sha256']
        pixel_differences=np.count_nonzero(np.bitwise_xor(ar['rgb'][:,1],br['rgb'][:,1]).max(-1),axis=(1,2))
        geometry=a['covered_vertices'].all(1)&b['covered_vertices'].all(1);exact=pixel_differences==0
        assert geometry.any() and exact[geometry].all()
        areas=[np.count_nonzero(w['object_masks'],axis=(2,3)) for w in [ar,br]]
        full=geometry&(areas[0][:,0]>=20)&(areas[1][:,0]>=20)&(areas[0][:,1]==0)&(areas[1][:,1]==0)
        hidden_interval=longest(full&exact);return_masks=[]
        for state,images,area in [(a,ar,areas[0]),(b,br,areas[1])]:
            threshold=max(20,int(np.ceil(.5*np.median(area[:32,0]))))
            return_masks.append((~state['covered_vertices'].any(1))&(area[:,1]>=threshold)&(images['point_visible'][:,1].sum(1)>=3))
        reveal_interval=longest(return_masks[0]&return_masks[1]&(np.arange(n)>=hidden_interval[1]))
        np.testing.assert_array_equal(hidden_interval,rendered['common_full_pixel_interval']);np.testing.assert_array_equal(reveal_interval,rendered['common_valid_reappearance_interval'])
        assert hidden_interval[0]>=75 and hidden_interval[1]-hidden_interval[0]>=10 and reveal_interval[1]-reveal_interval[0]>=10
        contrast=np.linalg.norm(a['xyz']-b['xyz'],axis=2).mean(1)
        ordering=[]
        for start,stop in [hidden_interval,reveal_interval]:
            assert float(contrast[start:stop].mean())>=.02
            order=[float(s['vertices'][start:stop,:36,2].mean()-s['vertices'][start:stop,45:,2].mean()) for s in [a,b]]
            assert order[0]>.002 and order[1]<-.002;ordering.append(order)
        with np.load(Path(rendered['path'])/'paired_metrics.npz') as metrics:
            for key,value in [('current_RGB_exact',exact),('different_current_pixels',pixel_differences),('geometry_full',geometry),('qualified_full',full),('material_contrast_m',contrast)]:
                np.testing.assert_allclose(metrics[key],value,rtol=0,atol=1e-12)
        video=Path(rendered['video']['path']) if isinstance(rendered['video'],dict) else Path(rendered['video'])
        if not video.is_absolute():video=Path(rendered['path'])/video
        assert sha256(video)==rendered['video']['sha256']
        cap=cv2.VideoCapture(str(video));decoded=0
        while True:
            ok,image=cap.read()
            if not ok:break
            assert image.shape[:2]==(304,1024);decoded+=1
        cap.release();assert decoded==n
        cases.append(dict(seed=rendered['seed'],hidden_interval=hidden_interval,reveal_interval=reveal_interval,
                          exact_RGB_all_hidden=True,hidden_material_contrast_m=float(contrast[slice(*hidden_interval)].mean()),
                          reveal_material_contrast_m=float(contrast[slice(*reveal_interval)].mean()),
                          height_order_hidden_and_reveal=ordering,video=str(video),video_sha256=sha256(video),video_frames=decoded))
        print('AUDITED CLOTH',cases[-1],flush=True)
    write_json(output,dict(status='passed_independent_matched_cloth_GT_audit',cases=cases,
               source_report_sha256=sha256(input_path/'report.json'),physics_report_sha256=sha256(physics_path),
               maximum_vertex_delta=max_vertex_delta,maximum_projection_delta=max_uv_delta,maximum_strain_delta=max_strain_delta,
               checked_visibility_labels=visibility_labels,checked_self_occlusion_labels=self_labels,checked_board_vertex_labels=coverage_labels,
               segmentation_scope='Saved mask readback only; no independent segmentation rerender. Full RGB equality and all vertex camera-box rays independently verified.',
               scope='Three development GT pairs, no learned world model predictions or memory claims.',auditor_sha256=sha256(__file__)))


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__);p.add_argument('--input',required=True);p.add_argument('--output',required=True);a=p.parse_args();audit(a.input,a.output)
