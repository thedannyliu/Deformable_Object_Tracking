"""Read-only independent mask/depth/material readback of strong natural gates."""
from pathlib import Path
import csv
import shutil
import subprocess
import numpy as np
import cv2
from .core import read_json,write_json,sha256,code_version,runtime
from .visual_review import _tile


def _interval(flags):
    changes=np.diff(np.r_[False,np.asarray(flags,dtype=bool),False].astype(int))
    starts,stops=np.flatnonzero(changes==1),np.flatnonzero(changes==-1)
    if not len(starts):return 0,0
    index=int(np.argmax(stops-starts));return int(starts[index]),int(stops[index])


def audit(input_path,output):
    import mujoco
    input_path,output=Path(input_path),Path(output)
    report=read_json(input_path/'report.json');assert report['status']=='completed_render_measurements'
    physics_path=Path(report['source_report']);physics=read_json(physics_path)
    assert sha256(physics_path)==report['source_report_sha256']
    assert physics['status']=='completed_development_measurements'
    assert len(report['rows'])==len(physics['rows'])
    sid=report['slurm_job_id']+'.'+report['slurm_step_id']
    command=['sacct','-n','-P','-j',sid,'--format=JobIDRaw,State,ExitCode,Elapsed']
    completed=subprocess.run(command,text=True,capture_output=True,check=True)
    assert any(line.startswith(sid+'|COMPLETED|0:0|') for line in completed.stdout.splitlines())
    output.mkdir(parents=True,exist_ok=False);(output/'media').mkdir()
    proof=dict(status='running',source_report_sha256=sha256(input_path/'report.json'),
               physics_report_sha256=sha256(physics_path),source_report=str(input_path/'report.json'),
               cases=[],scalar_checks=dict(pixel_fractions=0,point_visibility=0,point_knownness=0,material_coordinates=0,camera_depths=0),
               maximum_delta=dict(pixel_fractions=0.,material_xyz=0.,camera_depth=0.,projection_uv=0.),
               actual_slurm_command=command,actual_slurm_stdout=completed.stdout,code=code_version(),**runtime())
    write_json(output/'report.json',proof);summaries=[]
    gate=physics.get('settings',{}).get('render_gate',{})
    for row in report['rows']:
        kind,candidate,seed=row['kind'],row['candidate'],row['seed']
        folder=Path(row['output']);source=physics_path.parent/kind/candidate/f'seed{seed}'
        pr=next(r for r in physics['rows'] if all(r[k]==row[k] for k in ['kind','candidate','seed']))
        assert row['point_ids']==pr['point_ids']
        for path,digest in [(folder/'renders.npz',row['renders_sha256']),(folder/'comparison.mp4',row['video']['sha256']),
                            (source/'trajectory.npz',row['source_trajectory_sha256']),(source/'scene.xml',row['scene_sha256'])]:
            assert sha256(path)==digest,path
        with np.load(folder/'renders.npz') as a:arrays={k:a[k].copy() for k in a.files}
        with np.load(source/'trajectory.npz') as a:trajectory={k:a[k].copy() for k in a.files}
        clean,occluded=arrays['object_mask_clean'],arrays['object_mask_occluded']
        assert clean.shape==occluded.shape==(160,128,128) and not (occluded&~clean).any()
        assert np.array_equal(arrays['source_frame_ids'],trajectory['source_frame_ids'])
        area=clean.sum((1,2));visible_area=occluded.sum((1,2));fraction=np.full(160,np.nan);valid=area>0
        fraction[valid]=(area[valid]-visible_area[valid])/area[valid]
        np.testing.assert_allclose(fraction,arrays['occluded_object_pixel_fraction'],rtol=0,atol=1e-15,equal_nan=True)
        proof['scalar_checks']['pixel_fractions']+=160
        proof['maximum_delta']['pixel_fractions']=max(proof['maximum_delta']['pixel_fractions'],float(np.max(np.abs(fraction[valid]-arrays['occluded_object_pixel_fraction'][valid]))))
        model=mujoco.MjModel.from_xml_path(str(source/'scene.xml'));data=mujoco.MjData(model)
        camera_depth=[];projected=[]
        for frame in range(160):
            data.qpos[:]=trajectory['qpos'][frame];data.qvel[:]=trajectory['qvel'][frame]
            data.mocap_pos[:]=trajectory['actions'][frame].reshape(2,3);mujoco.mj_forward(model,data)
            ids=trajectory['material_geom_ids'];offsets=trajectory['material_local_offsets']
            xyz=data.geom_xpos[ids]+np.matmul(data.geom_xmat[ids].reshape(-1,3,3),offsets[:,:,None])[:,:,0]
            delta=float(np.max(np.abs(xyz-trajectory['xyz'][frame])));assert delta<=1e-12
            proof['maximum_delta']['material_xyz']=max(proof['maximum_delta']['material_xyz'],delta)
            local=np.matmul(xyz-data.cam_xpos[0],data.cam_xmat[0].reshape(3,3))
            depth=-local[:,2];focal=64/np.tan(np.deg2rad(model.cam_fovy[0])/2)
            uv=np.column_stack((63.5+focal*local[:,0]/depth,63.5-focal*local[:,1]/depth))
            delta=float(np.max(np.abs(uv-trajectory['uv'][frame])));assert delta<=1e-10
            proof['maximum_delta']['projection_uv']=max(proof['maximum_delta']['projection_uv'],delta)
            camera_depth.append(depth);projected.append(uv)
        camera_depth=np.asarray(camera_depth);projected=np.asarray(projected)
        delta=float(np.max(np.abs(camera_depth-arrays['point_camera_depth'])));assert delta<=1e-12
        proof['maximum_delta']['camera_depth']=max(proof['maximum_delta']['camera_depth'],delta)
        difference=np.abs(arrays['sampled_render_depth']-camera_depth[:,None,:])
        inside=(projected>=0).all(-1)&(projected<128).all(-1)&(camera_depth>0)
        vis=inside[:,None,:]&(difference<.006)
        known=(~inside[:,None,:])|(difference<.003)|(difference>.012)
        np.testing.assert_array_equal(vis,arrays['point_visible']);np.testing.assert_array_equal(known,arrays['point_visibility_known'])
        proof['scalar_checks']['point_visibility']+=vis.size;proof['scalar_checks']['point_knownness']+=known.size
        proof['scalar_checks']['material_coordinates']+=trajectory['xyz'].size;proof['scalar_checks']['camera_depths']+=camera_depth.size
        min_ref=gate.get('minimum_reference_pixels',20);min_points=gate.get('minimum_visible_known_points',4)
        min_area=max(min_ref,int(np.ceil(gate.get('minimum_return_area_fraction',.5)*np.median(area[:32]))))
        assert (row['minimum_reference_pixels'],row['minimum_return_pixels'],row['minimum_visible_known_points'])==(min_ref,min_area,min_points)
        full=(fraction>=.99)&(area>=min_ref);clear=fraction<=.01
        counts=(vis[:,1]&known[:,1]).sum(1);returned=clear&(area>=min_area)&(counts>=min_points)
        s,e=_interval(full);rs,re=_interval(returned&(np.arange(160)>=e))
        assert [s,e]==row['consecutive_full_pixel_interval'] and [rs,re]==row['consecutive_clear_reappearance_interval']
        xyz=trajectory['xyz'];motion=float(np.sqrt(((xyz[e-1]-xyz[s])**2).sum(-1)).mean()) if e>s else 0.
        distances=np.sqrt(((xyz[:,:,None]-xyz[:,None,:])**2).sum(-1));upper=np.triu_indices(8,1)
        shape=float(np.abs(distances[s:e]-distances[s])[:,upper[0],upper[1]].mean(1).max()) if e>s else 0.
        assert abs(motion-row['pixel_full_interval_displacement_m'])<1e-12 and abs(shape-row['pixel_full_interval_max_mean_pair_change_m'])<1e-12
        passed=bool(pr['passed'] and clear[:32].all() and s>=32 and e-s>=10 and re-rs>=10 and motion>=gate.get('minimum_hidden_motion_m',.03) and (kind!='rope' or shape>=gate.get('minimum_hidden_pair_change_m',.01)))
        assert passed==row['render_gate_passed']
        capture=cv2.VideoCapture(str(folder/'comparison.mp4'));count=0
        while True:
            ok,_=capture.read()
            if not ok:break
            count+=1
        capture.release();assert count==160
        slug=f'{kind}_{candidate}_seed{seed}';destination=output/'media'/(slug+'.mp4');shutil.copyfile(folder/'comparison.mp4',destination)
        assert sha256(destination)==row['video']['sha256']
        frames=[0,31,s,min(max(e-1,0),159),rs if re>rs else 140,159]
        grid=np.concatenate([np.concatenate([_tile(images[t],f'{label} / f{t}',f'board-off area {area[t]}, visible points {counts[t]}/8') for t in frames],axis=1) for label,images in [('GT board-off',arrays['rgb_clean']),('GT board-on',arrays['rgb_occluded'])]],axis=0)
        png=output/'media'/(slug+'.png');cv2.imwrite(str(png),cv2.cvtColor(grid,cv2.COLOR_RGB2BGR))
        assert np.array_equal(cv2.cvtColor(cv2.imread(str(png)),cv2.COLOR_BGR2RGB),grid)
        summary=dict(kind=kind,candidate=candidate,seed=seed,passed=passed,physics_query_passed=pr['passed'],
                     full_start=s,full_stop=e,full_frames=e-s,reveal_start=rs,reveal_stop=re,reveal_frames=re-rs,
                     min_required_return_pixels=min_area,min_return_pixels=int(area[rs:re].min()) if re>rs else None,
                     min_return_known_visible_points=int(counts[rs:re].min()) if re>rs else None,
                     hidden_displacement_m=motion,hidden_max_mean_pair_change_m=shape,
                     undefined_reference_frames=int((~valid).sum()),video=str(destination))
        summaries.append(summary);proof['cases'].append(dict(**summary,point_ids=row['point_ids'],source_trajectory_sha256=row['source_trajectory_sha256'],renders_sha256=row['renders_sha256'],video_sha256=sha256(destination),keyframes=str(png),keyframes_sha256=sha256(png)))
        write_json(output/'report.json',proof);print('NATURAL AUDIT',kind,candidate,seed,passed,flush=True)
    selected={kind:next((name for name,_,_ in physics['candidate_order'] if len([r for r in summaries if r['kind']==kind and r['candidate']==name])==3 and all(r['passed'] for r in summaries if r['kind']==kind and r['candidate']==name)),None) for kind in ['rope','rigid']}
    assert selected==report['selected_candidates']
    with (output/'summary.csv').open('w',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(summaries[0]),lineterminator='\n');writer.writeheader();writer.writerows(summaries)
    proof.update(status='passed_independent_GT_readback',selected_candidates=selected,summary_sha256=sha256(output/'summary.csv'),scope='Development GT validity only; no learned-model inference or memory claim. Visibility arithmetic independently recomputed from saved raster depth samples and independently restored material state; raster-depth generation itself is not a separate renderer implementation.')
    write_json(output/'report.json',proof)
