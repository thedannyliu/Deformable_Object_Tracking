"""Frozen source selection, selective ZIP extraction and paired VR reference preparation."""
from tracking_benchmark import repository_relative_path
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import struct
import time
import traceback
import zlib

from tracking_benchmark.campaigns.vr_fair_worker import ROOT, MODELS, sha, write

CATEGORIES = ['Tshirt', 'Trousers', 'Top', 'Skirt']
REVISION = '2d49d4ca4c9f7c6d8f97daedbeea99ccbb024878'
CENTRAL = ROOT / 'data/vr_folding/subset_v1/central_directory.bin'
CENTRAL_SHA = '448ab39df2236a89c3abda3ab7894ad5cc41f5b2d91ead79b5b995845120a43d'


def verified_member(path, entry):
    """An interrupted write must not be mistaken for a complete cached ZIP member."""
    path=Path(path)
    if not path.is_file() or path.stat().st_size!=entry['size']:return False
    return zlib.crc32(path.read_bytes()) & 0xffffffff == entry['crc32']


def inventory(root, data, target_per_category=6, reserves=2, source_selection_name='selection.json'):
    frozen = root / 'candidate_plan.json'
    if frozen.exists() and (root/'extraction_plan.json').exists():
        return json.loads(frozen.read_text())
    excluded = {'00068'}
    prior = []
    for p in sorted((ROOT / 'data/vr_folding').glob('*/selection.json')):
        d = json.loads(p.read_text())
        excluded.update(g.split('_')[0] for g in d['groups'])
        prior.append(dict(path=str(repository_relative_path(p, ROOT)), sha256=sha(p)))
    groups = defaultdict(list)
    with CENTRAL.open('rb') as f:
        b = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        for x in re.finditer(rb'/samples/([^/]+)/mesh/cloth_verts/\.zarray', b):
            sample = x.group(1).decode(); group = sample.rsplit('_', 1)[0]
            groups[group].append(sample)
        b.close()
    by_asset = {}
    for g in sorted(groups):
        asset = g.split('_')[0]
        if asset in excluded or len(groups[g]) < 32:
            continue
        by_asset.setdefault(asset, g)
    candidates = []
    for category in CATEGORIES:
        gs = [g for g in by_asset.values() if g.split('_')[1] == category]
        gs.sort(key=lambda g: hashlib.sha256(('vr-fair-20261028-seed0:' + g.split('_')[0]).encode()).hexdigest())
        assert len(gs) >= target_per_category + reserves
        for rank, g in enumerate(gs[:target_per_category + reserves]):
            candidates.append(dict(group=g, asset=g.split('_')[0], category=category,
                                   category_rank=rank, samples=sorted(set(groups[g])),
                                   export_frames=len(set(groups[g]))))
    plan = dict(protocol='vr-fair-v1', source_revision=REVISION, seed=0,
                central_sha256=sha(CENTRAL), excluded_asset_ids=sorted(excluded),
                historical_selections=prior, inventory_motion_count=len(groups),
                target_per_category=target_per_category, evaluation_per_category=target_per_category-1, queries=16,
                minimum_exports=32, models=MODELS, conditions=['uniform','texture'],
                candidates=candidates, selection='seeded hash of unique asset ID; first lexical eligible motion; metadata only')
    assert plan['central_sha256'] == CENTRAL_SHA
    write(frozen, plan)
    selected = {x['group']:set(x['samples']) for x in candidates}
    entries = defaultdict(list)
    with CENTRAL.open('rb') as f:
        b = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ); p=0
        while p+46 <= len(b):
            if b[p:p+4] != b'PK\x01\x02': raise ValueError(f'Invalid central directory at {p}')
            v=struct.unpack('<4s6H3L5H2L', b[p:p+46]); n,e,c=v[10:13]
            name=b[p+46:p+46+n].decode(); p+=46+n+e+c
            if '/samples/' not in name or '/mesh/' not in name: continue
            sample=name.split('/samples/')[1].split('/')[0]; group=sample.rsplit('_',1)[0]
            if group not in selected or sample not in selected[group]: continue
            leaf=name.split('/mesh/')[1]
            if not any(leaf.startswith(k+'/') for k in ['cloth_verts','cloth_faces_tri','cloth_nocs_verts']):continue
            if name.endswith('/'):continue
            entries[group].append(dict(name=name, sample=sample, group=group, method=v[4], crc32=v[7],
                                       compressed_size=v[8], size=v[9], disk=v[13], offset=v[16]))
        b.close()
    for x in candidates:
        x['entries']=entries[x['group']]
        assert len(x['entries']) >= 6*len(x['samples'])
    write(data/'source'/source_selection_name, dict(revision=REVISION, groups=list(selected),
          samples={g:sorted(s) for g,s in selected.items()}, central_sha256=CENTRAL_SHA,
          selection='Frozen metadata-only stratified asset plan; all selected exports'))
    write(root/'extraction_plan.json', dict(candidates=candidates, source_revision=REVISION))
    return plan


def extract(candidate, source, inventory_root=None):
    import requests
    marker=source/'downloads'/f"{candidate['group']}.json"
    if marker.exists():return
    inventory_root = ROOT if inventory_root is None else Path(inventory_root)
    files=json.loads((inventory_root/'results/public_gt_20261013/vr_archive_inventory.json').read_text())
    files=sorted([x for x in files if re.search(r'folding_dataset\.(?:z\d+|zip)$',x['path'])],
                 key=lambda x:int(x['path'].rsplit('.z',1)[1]) if not x['path'].endswith('.zip') else 99999)
    base=f'https://huggingface.co/datasets/robotflow/vr-folding/resolve/{REVISION}/'
    def ranged(disk,start,size):
        parts=[]
        while size:
            file=files[disk]; take=min(size,file['size']-start)
            if take<=0:raise ValueError('Invalid ZIP range')
            for attempt in range(4):
                try:
                    r=requests.get(base+file['path'],headers={'Range':f'bytes={start}-{start+take-1}'},timeout=75)
                    r.raise_for_status()
                    assert r.status_code==206 and len(r.content)==take
                    parts.append(r.content);break
                except Exception:
                    if attempt==3:raise
                    time.sleep(2**attempt)
            disk+=1;start=0;size-=take
        return b''.join(parts)
    blocks=defaultdict(list)
    for e in candidate['entries']:
        blocks[(e['disk'],e['offset']//(2**21)*2**21)].append(e)
    def one(item):
        (disk,start),rows=item
        if all(verified_member(source/'extracted'/e['name'],e) for e in rows):return 0
        end=max(e['offset']+30+len(e['name'].encode())+e['compressed_size']+4096 for e in rows)
        raw=ranged(disk,start,end-start)
        for e in rows:
            pos=e['offset']-start;h=struct.unpack('<4s5H3L2H',raw[pos:pos+30]);assert h[0]==b'PK\x03\x04'
            n,extra=h[-2:];compressed=raw[pos+30+n+extra:pos+30+n+extra+e['compressed_size']]
            value=zlib.decompress(compressed,-15) if e['method']==8 else compressed
            assert len(value)==e['size'] and zlib.crc32(value)==e['crc32']
            path=source/'extracted'/e['name'];path.parent.mkdir(parents=True,exist_ok=True)
            if path.exists() and not verified_member(path,e):
                preserved=source/'interrupted_members'/e['name']
                preserved.parent.mkdir(parents=True,exist_ok=True)
                if not preserved.exists():preserved.write_bytes(path.read_bytes())
            temporary=path.with_name(path.name+f'.{os.getpid()}.tmp')
            temporary.write_bytes(value)
            os.replace(temporary,path)
            for parent in path.parent.parents:
                if parent==source/'extracted':break
                (parent/'.zgroup').write_text('{"zarr_format":2}')
        return len(raw)
    with ThreadPoolExecutor(4) as pool:bytes_read=sum(pool.map(one,blocks.items()))
    write(marker,dict(group=candidate['group'],members=len(candidate['entries']),range_bytes=bytes_read,
          revision=REVISION,numeric_crc_verified=True,completed_unix=time.time()))


def prepare_one(candidate, data_text, artifact_root=None):
    artifact_root = ROOT if artifact_root is None else Path(artifact_root)
    import numpy as np
    import zarr
    from tracking_benchmark.data.public_gt_data import raster, select_spread, save_clip
    from tracking_benchmark.data.public_gt_ray_visibility import exact_visibility, material_equivalence
    data=Path(data_text);source=data/'source';group=candidate['group'];category=candidate['category']
    done=data/'quality'/f'{group}.json'
    if done.exists():return json.loads(done.read_text())
    start=time.monotonic()
    try:
        extract(candidate,source)
        z=zarr.open(source/'extracted/vr_folding_dataset.zarr'/category,mode='r')
        names=candidate['samples'];first=z['samples'][names[0]]['mesh']
        canonical=first['cloth_nocs_verts'][:];faces=first['cloth_faces_tri'][:];v0=first['cloth_verts'][:]
        center=(v0.min(0)+v0.max(0))/2;scale=max(np.ptp(v0[:,[0,2]],axis=0))*1.5
        k=np.array([[220/scale,0,128],[0,220/scale,128],[0,0,1.]])
        def camera(v):return np.c_[v[:,0]-center[0],v[:,2]-center[2],1-(v[:,1]-center[1])]
        def lighting(vc):
            normal=np.cross(vc[faces[:,1]]-vc[faces[:,0]],vc[faces[:,2]]-vc[faces[:,0]])
            normal/=np.maximum(np.linalg.norm(normal,axis=-1,keepdims=True),1e-9)
            light=.5+.5*np.abs(normal@np.array([.2,.3,.9327]))
            return light,(np.array([75,120,185])[None]*light[:,None]).astype(np.uint8)
        classes0,reps0=material_equivalence(canonical,v0[None])
        initial=camera(v0);_,color=lighting(initial);depth,im,u0=raster(initial,faces,k,[256,256],color)
        # Exact first-frame visibility only. Evaluate representative vertices in bounded chunks.
        initial_visible=np.zeros(len(v0),bool)
        for a in range(0,len(reps0),128):
            ids0=reps0[a:a+128];v,known,_=exact_visibility(initial,faces,k,ids0,[256,256],material_classes=classes0)
            initial_visible[ids0]=v&known
        ids=select_spread(u0,initial_visible,n=16)
        assert len(ids)==16,'Fewer than16unambiguous first-frame material points'
        frozen_initial=np.c_[np.zeros(16),u0[ids]].copy()
        write(data/'initial_queries'/f'{group}.json',dict(ids=ids.tolist(),queries=frozen_initial.tolist(),
              scope='First-frame-only selection, before reading later material poses'))
        poses=np.array([z['samples'][n]['mesh']['cloth_verts'][:] for n in names])
        assert np.isfinite(poses).all()
        classes,reps=material_equivalence(canonical,poses)
        assert len(set(classes[ids]))==16
        material=(canonical-canonical.min(0))/max(float(np.ptp(canonical,axis=0).max()),1e-9)
        uniform=[];texture=[];uv=[];visible=[];known=[]
        for t,name in enumerate(names):
            mesh=z['samples'][name]['mesh'];np.testing.assert_array_equal(mesh['cloth_faces_tri'][:],faces)
            np.testing.assert_allclose(mesh['cloth_nocs_verts'][:],canonical,atol=1e-6,rtol=0)
            vc=camera(poses[t]);light,colors=lighting(vc)
            _,plain,u=raster(vc,faces,k,[256,256],colors)
            _,textured,_=raster(vc,faces,k,[256,256],colors,material_coordinates=material,
                               texture_amplitude=64,texture_seed=0,texture_lighting=light)
            v,kn,_=exact_visibility(vc,faces,k,ids,[256,256],material_classes=classes)
            vv=np.zeros(len(v0),bool);kk=np.zeros(len(v0),bool);vv[ids]=v;kk[ids]=kn
            uniform.append(plain);texture.append(textured);uv.append(u);visible.append(vv);known.append(kk)
        assert np.array(visible)[0,ids].all() and np.array(known)[0,ids].all()
        np.testing.assert_allclose(np.array(uv)[0,ids],frozen_initial[:,1:],atol=1e-8,rtol=0)
        hashes={e['name']:sha(source/'extracted'/e['name']) for e in candidate['entries']}
        source_hash=hashlib.sha256(json.dumps(hashes,sort_keys=True).encode()).hexdigest()
        frames=[int(n.rsplit('_',1)[1]) for n in names]
        canonical_hash=hashlib.sha256(canonical.tobytes()+faces.tobytes()).hexdigest()
        paths=[]
        for condition,rgb in [('uniform',uniform),('texture',texture)]:
            out=data/'prepared'/f'{condition}_{group}'
            source_condition_hash=hashlib.sha256((source_hash+condition).encode()).hexdigest()
            meta=dict(dataset='VR-Folding-rendered-fair-v1',source_group=group,category=category,
                      source_sha256=source_condition_hash,source_mesh_sha256=source_hash,
                      source_path=str(source),source_revision=REVISION,condition=condition,
                      reference_kind='Fixed simulation material vertex; continuous ray reference',
                      visibility_kind='Continuous self-visibility; nonincident coplanar ties unknown; no hands',
                      identity='First-frame-selected material IDs, full-pose duplicate validation reference-only',
                      canonical_mesh_sha256=canonical_hash,
                      renderer=dict(center=center.tolist(),intrinsics=k.tolist(),camera='first-frame bounds; fixed overhead',
                                    hands=False,texture=condition,texture_seed=0,texture_amplitude=64 if condition=='texture' else 0))
            save_clip(out,np.array(rgb),np.array(uv),np.array(visible),np.array(known),ids,meta,frames,
                      dict(initial_selection='16spatially spread first-frame-visible unique material IDs',
                           source_mesh_sha256=source_hash,canonical_mesh_sha256=canonical_hash,
                           reference_adapter_sha256=sha(__file__),member_hashes=hashes))
            paths.append(str(repository_relative_path(out, artifact_root)))
        a=np.load(artifact_root/paths[0]/'gt.npz');b=np.load(artifact_root/paths[1]/'gt.npz')
        for key in a.files:np.testing.assert_array_equal(a[key],b[key])
        assert sha(artifact_root/paths[0]/'gt.npz')==sha(artifact_root/paths[1]/'gt.npz')
        row=dict(group=group,category=category,asset=candidate['asset'],status='reference_valid',
                 paths=paths,frames=len(frames),queries=16,source_frame_ids=frames,
                 canonical_mesh_sha256=canonical_hash,preparation_seconds=time.monotonic()-start)
    except Exception as e:
        row=dict(group=group,category=category,asset=candidate['asset'],status='reference_excluded',
                 error=repr(e),traceback=traceback.format_exc(),preparation_seconds=time.monotonic()-start)
    write(done,row)
    return row


def enqueue(root,row,split,number):
    for path in row['paths']:
        clip=ROOT/path;meta=json.loads((clip/'metadata.json').read_text())
        job=dict(path=path,clip=clip.name,source_group=row['group'],category=row['category'],
                 condition=meta['condition'],split=split,frames=row['frames'],
                 query_sha256=sha(clip/'queries.json'),metadata_sha256=sha(clip/'metadata.json'),
                 gt_sha256=sha(clip/'gt.npz'),rgb_sha256=sha(clip/'rgb.npy'))
        for model in MODELS:
            write(root/'queue'/model/f'{number:03d}_{clip.name}.json',job)


def run(root,data,workers):
    root=root.resolve();data=data.resolve();root.mkdir(parents=True,exist_ok=True)
    plan=inventory(root,data)
    extraction=json.loads((root/'extraction_plan.json').read_text())['candidates']
    candidates={(x['category'],x['category_rank']):x for x in extraction}
    selected=defaultdict(list);exclusions=[];seen_hashes=set()
    # One round at a time ensures the split and reserve order never depend on completion speed.
    with ProcessPoolExecutor(max_workers=workers) as pool:
        for rank in range(8):
            jobs=[(cat,pool.submit(prepare_one,candidates[cat,rank],str(data)))
                  for cat in CATEGORIES if len(selected[cat])<6]
            for category,future in jobs:
                row=future.result()
                if row['status']=='reference_valid' and row['canonical_mesh_sha256'] in seen_hashes:
                    row=dict(row,status='reference_excluded',error='Exact canonical mesh duplicate across selected assets')
                if row['status']!='reference_valid':
                    exclusions.append(row)
                else:
                    seen_hashes.add(row['canonical_mesh_sha256'])
                    row['split']='development' if not selected[category] else 'evaluation'
                    selected[category].append(row)
                    if row['split']=='development':enqueue(root,row,'development',0)
                write(root/'preparation_progress.json',dict(selected=dict(selected),exclusions=exclusions,updated_unix=time.time()))
                print(row['group'],row['status'],round(row['preparation_seconds'],1),flush=True)
            if all(len(selected[c])>=6 for c in CATEGORIES):break
    if not all(len(selected[c])>=4 for c in CATEGORIES):raise RuntimeError('Insufficient balanced reference-valid sources')
    # Wait on development shapes/operations before opening evaluation queue; do not read scores.
    start=time.monotonic();expected=8*len(MODELS)
    while True:
        completed=[json.loads(p.read_text()) for p in (root/'job_results').glob('*/*.json')]
        dev=[r for r in completed if r['split']=='development']
        if any(r['status']!='completed' for r in dev):raise RuntimeError('Development inference/validation failed; inspect immutable attempts')
        if len(dev)==expected:break
        if time.monotonic()-start>3600:raise RuntimeError('Development workers not ready within bounded gate')
        time.sleep(5)
    count=6 if all(len(selected[c])>=6 for c in CATEGORIES) else 4
    # Conservative development cost forecast for each model independently; no evaluation outcome read.
    rates={m:max(r['process_seconds']/r['frames'] for r in dev if r['model']==m) for m in MODELS}
    estimates={m:2*sum(2*r['frames']*rates[m] for c in CATEGORIES for r in selected[c][1:count]) for m in MODELS}
    if max(estimates.values())>5400:count=4
    rows=[r for c in CATEGORIES for r in selected[c][:count]]
    write(root/'frozen_evaluation_plan.json',dict(protocol='vr-fair-v1',models=MODELS,assets=rows,
          exclusions=exclusions,assets_per_category=count,evaluation_assets=4*(count-1),
          development_timing_per_frame=rates,forecast_2x_seconds_by_model=estimates,
          frozen_unix=time.time(),selection_scope='Reference QC and development timing only; no evaluation inference or score'))
    for index,row in enumerate(rows,1):
        if row['split']=='evaluation':enqueue(root,row,'evaluation',index)
    write(root/'queue_closed.json',dict(status='all selected jobs queued',assets=len(rows),
                                      expected_runs=len(rows)*2*len(MODELS),created_unix=time.time()))
    print('EVALUATION PLAN FROZEN',len(rows),'assets',len(rows)*2*len(MODELS),'runs',flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,required=True);p.add_argument('--data',type=Path,required=True)
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    try:run(a.root,a.data,a.workers)
    except Exception:
        write(a.root/'preparation_failure.json',dict(traceback=traceback.format_exc(),time=time.time()))
        raise
