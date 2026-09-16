"""Instrument official drivers without editing upstream tracking code.

Sample geometry metrics are not independent material-point accuracy.
"""
import argparse
import importlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time
import numpy as np

ROOT=Path(__file__).resolve().parents[1]
REPO=ROOT/'external/trackDeform3D'
sys.path.insert(0,str(REPO))
from utils.data_loading import load_chunk_data
from utils.transforms import load_transforms, get_ee_positions_cam


def plain(x):
    if isinstance(x,dict):return {str(k):plain(v) for k,v in x.items()}
    if isinstance(x,(list,tuple)):return [plain(v) for v in x]
    if isinstance(x,np.ndarray):return x.tolist()
    if isinstance(x,np.generic):return x.item()
    return x


def main():
    p=argparse.ArgumentParser();p.add_argument('--object',choices=['fabric','cloth','dlo'],required=True)
    p.add_argument('--variants',default='official:1,observation:1,official:2,official:3,official:6')
    p.add_argument('--repeats',type=int,default=3);p.add_argument('--frames',type=int,default=300)
    a=p.parse_args();kind=a.object;chunk={'fabric':14,'cloth':0,'dlo':1}[kind]
    base=ROOT/'data/trackdeform_samples/input_data'/kind
    mask_file,mask_key={'fabric':('fg_mask.npz','fg_mask'),'cloth':('fg_masks/masks.npz','masks'),'dlo':('masks/masks.npz','masks')}[kind]
    t0=time.perf_counter();data=load_chunk_data(base/f'chunk_{chunk}',mask_file,mask_key,required=True)
    tf=load_transforms(base/'calibration');load_seconds=time.perf_counter()-t0
    count=min(a.frames,data['n_frames'],len(data['depth']),len(data['masks']))
    assert count==a.frames, f'Expected {a.frames} frames; found {count}'
    data={k:v[:count] if isinstance(v,np.ndarray) else v for k,v in data.items()};data['n_frames']=count
    ee=np.array([get_ee_positions_cam(l,r,tf['T_left_base2cam'],tf['T_right_base2cam']) for l,r in zip(data['left_poses'],data['right_poses'])])
    driver=importlib.import_module(kind+'_tracking')
    # The official CLI sets these class constants before calling process_clip.
    # Reproduce that setup when importing the driver as a module.
    if kind=='cloth':driver.ClothTracker.GRID_ROWS=9;driver.ClothTracker.GRID_COLS=9
    if kind=='fabric':driver.FabricTracker.GRID_ROWS=6;driver.FabricTracker.GRID_COLS=6
    if kind!='dlo':ee,ee_outliers=driver.filter_ee_outliers(ee,velocity_threshold=80.,window_size=3)
    else:ee_outliers=[]
    cls={'fabric':getattr(driver,'FabricTrackerFull',None),'cloth':getattr(driver,'ClothTrackerFull',None),'dlo':getattr(driver,'WireTracker',None)}[kind]
    original=cls.process_frame;renderer=driver.render_tracking_video
    # Uniform first-300-frame selection, never the tail selected by an upstream max_frames default.
    for variant in a.variants.split(','):
        mode,step=variant.split(':');step=int(step)
        if kind=='dlo' and mode=='observation':continue
        ids=np.arange(0,count,step);fps=30/step
        selected={k:v[ids] if isinstance(v,np.ndarray) else v for k,v in data.items()};selected['n_frames']=len(ids)
        selected_ee=ee[ids] if mode=='official' else None
        for repeat in range(a.repeats if step==1 and mode=='official' else 1):
            out=ROOT/'results/3d_audit/trackdeform'/kind/f'{mode}_{fps:g}fps_rep{repeat}'
            out.mkdir(parents=True,exist_ok=True)
            if (out/'audit.json').exists():continue
            timings=[];modes=[];finite=[]
            def instrument(self,*args,**kwargs):
                start=time.perf_counter();r=original(self,*args,**kwargs);timings.append(time.perf_counter()-start)
                modes.append(r.get('mode','unspecified'));kp=r.get('keypoints')
                finite.append(float(np.isfinite(kp).all(-1).mean()) if kp is not None and len(kp) else 0.)
                return r
            cls.process_frame=instrument
            driver.render_tracking_video=renderer if repeat==0 else lambda *args,**kwargs:None
            np.random.seed(0);start=time.perf_counter()
            if kind=='fabric':result=driver.process_clip(selected,tf,selected_ee,0,0,len(ids),out,6,6,fps=fps,sigma=3.)
            elif kind=='cloth':result=driver.process_clip(selected,tf,selected_ee,0,0,len(ids),out,9,9,fps=fps,segment_interior_nodes=[1,1,5,3,5,1,1,7],sigma=3.)
            else:result=driver.process_clip(selected,tf,selected_ee,0,0,len(ids),out,n_keypoints=15,fps=fps)
            total=time.perf_counter()-start
            cls.process_frame=original;driver.render_tracking_video=renderer
            updates=np.array(timings[1:]);rows=result['all_metrics']['Full']
            valid_rows=[r for r in rows[1:] if r['success'] and np.isfinite(r['edge_rmse_mm']) and np.isfinite(r['cd'])]
            metric=dict(successful_metric_frames=len(valid_rows),total_postinit_frames=len(rows)-1,
                        success_fraction=len(valid_rows)/max(len(rows)-1,1),
                        edge_rmse_mm_mean=float(np.mean([r['edge_rmse_mm'] for r in valid_rows])) if valid_rows else None,
                        chamfer_mm_mean=float(np.mean([r['cd'] for r in valid_rows])) if valid_rows else None)
            audit=dict(object=kind,mode=mode,input_fps=fps,repeat=repeat,source_frame_ids=ids.tolist(),frames=len(ids),
                       shape=selected['depth'].shape,init_seconds=timings[0],core_seconds=sum(timings),
                       core_fps=len(timings)/sum(timings),update_p50_ms=float(np.median(updates)*1000),update_p95_ms=float(np.quantile(updates,.95)*1000),
                       driver_seconds=total,load_seconds=load_seconds,peak_process_rss_gib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/2**20,
                       metrics=metric,per_frame_seconds=timings,frame_modes=modes,finite_node_fraction=finite,
                       upstream_summary=result['summary_rows'],ee_outliers=plain(ee_outliers),
                       repo_commit=subprocess.check_output(['git','-C',str(REPO),'rev-parse','HEAD'],text=True).strip(),
                       job_id=os.environ.get('SLURM_JOB_ID'),host=platform.node(),cpu=platform.processor(),threads=os.environ.get('OMP_NUM_THREADS'),
                       interpretation='Shape agreement against the input point cloud, not independent material-point accuracy. Raw tracks scored; smoothed video is offline.',
                       timing_scope='process_frame includes segmentation from supplied masks and depth; excludes file loading, upstream mask production, rendering and metric calculation',
                       ee_policy='official EE association, not assumed hard replacement' if mode=='official' else 'ee_poses_3d=None throughout initialization and tracking')
            (out/'audit.json').write_text(json.dumps(plain(audit),indent=2))
            (out/'frame_metrics.json').write_text(json.dumps(plain(rows),indent=2))
            print('AUDIT COMPLETE',json.dumps({k:v for k,v in audit.items() if k in ['object','mode','input_fps','repeat','core_fps','metrics','driver_seconds']}),flush=True)


if __name__=='__main__':main()
