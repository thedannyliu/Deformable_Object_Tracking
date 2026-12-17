"""Materialize paired RGB/trajectory clips exclusively from GarmentTracking training instances."""
import argparse
from collections import defaultdict, Counter
from concurrent.futures import ProcessPoolExecutor
import hashlib
import json
import mmap
import re
import struct
import sys
from pathlib import Path

import numpy as np

PROJECT = Path(__file__).resolve().parents[1]
AUDIT = PROJECT.parent / 'mu_zero_tracking_audit'
sys.path.insert(0, str(AUDIT/'scripts'))
from vr_fair_prepare import CENTRAL, CENTRAL_SHA, CATEGORIES, REVISION, extract, prepare_one
from vr_fair_worker import write, sha

# prepare_one records paths relative to the audit checkout. The symlink in PROJECT/data
# resolves to our team's shared directory; source files belong to this project.
DATA = AUDIT/'..'/PROJECT.name/'data/VR_Folding_train'
META = DATA/'manifest'
N_PER_CATEGORY = 62
RESERVES = 6


def plan():
    assert sha(CENTRAL) == CENTRAL_SHA
    queue = AUDIT/'results/vr_fair100_20261028/queue/alltracker'
    banned = {json.loads(p.read_text())['source_group'].split('_')[0] for p in queue.glob('*.json')}
    assert len(banned) == 100
    with CENTRAL.open('rb') as f, mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ) as data:
        groups = defaultdict(set)
        all_ids = defaultdict(set)
        for match in re.finditer(rb'/samples/(\d+_[A-Za-z]+_\d+_\d+)/\.zgroup',data):
            asset,cat,_,_ = match[1].decode().split('_')
            all_ids[cat].add(asset)
        for match in re.finditer(rb'/samples/([^/]+)/mesh/cloth_verts/\.zarray',data):
            sample = match[1].decode()
            groups[sample.rsplit('_',1)[0]].add(sample)
        assert set(all_ids)==set(CATEGORIES)
        candidates = {}
        splits = {}
        for cat in CATEGORIES:
            # Upstream groups_df.groupby(instance) gives sorted instance IDs, per category.
            ids = sorted(all_ids[cat])
            assert set(ids)=={g.split('_')[0] for g in groups if g.split('_')[1]==cat}
            order = np.random.RandomState(0).permutation(ids).tolist()
            n = int(len(ids)*.1)
            splits[cat] = dict(train=order[:-2*n],val=order[-2*n:-n],test=order[-n:])
        reserved = set(banned)
        for split in splits.values():
            reserved.update(split['val']+split['test'])
        for cat in CATEGORIES:
            available = set(splits[cat]['train'])-reserved
            motions = {}
            for g in sorted(groups):
                aid,c,_ = g.split('_')
                if c==cat and aid in available and len(groups[g])>=32:
                    motions.setdefault(aid,g)
            chosen=sorted(motions,key=lambda aid: hashlib.sha256(('dt-vr-train-1:'+aid).encode()).digest())[:N_PER_CATEGORY+RESERVES]
            assert len(chosen)==N_PER_CATEGORY+RESERVES
            reserved.update(chosen)
            for rank,asset in enumerate(chosen):
                g=motions[asset]
                samples=sorted(groups[g])
                # Use the entire folding motion at a fixed 32 sampled exports.
                samples=[samples[k] for k in np.linspace(0,len(samples)-1,32).astype(int)]
                candidates[g]=dict(group=g,category=cat,asset=asset,rank=rank,samples=samples,entries=[])
        selected={s for c in candidates.values() for s in c['samples']}
        start=unpacked=member_count=0
        while start+46<=len(data):
            h=struct.unpack_from('<4s6H3L5H2L',data,start)
            assert h[0]==b'PK\x01\x02'
            size,extra,comment=h[10:13]
            name=data[start+46:start+46+size].decode()
            start+=46+size+extra+comment
            unpacked+=h[9]
            member_count+=1
            if '/samples/' not in name or '/mesh/' not in name or name.endswith('/'):continue
            sample=name.split('/samples/')[1].split('/')[0]
            if sample not in selected:continue
            if name.split('/mesh/')[1].split('/')[0] not in ('cloth_verts','cloth_faces_tri','cloth_nocs_verts'):continue
            g=sample.rsplit('_',1)[0]
            candidates[g]['entries'].append(dict(name=name, sample=sample, group=g, method=h[4],crc32=h[7],
                 compressed_size=h[8],size=h[9],disk=h[13],offset=h[16]))
        for g,c in candidates.items():
            assert len(c['entries'])>=6*32
            write(META/'groups'/(g+'.json'),c)
        write(META/'split.json',dict(official_code='83d3a085e5e6b30f81ab05ea75e37798d3221d5d',revision=REVISION,central_sha256=CENTRAL_SHA,
              splits=splits,excluded_benchmark_ids=sorted(banned),zip_members=member_count,zip_uncompressed_member_bytes=unpacked,
              candidates=[{k:v for k,v in c.items() if k not in ('samples','entries')} for c in candidates.values()]))


def download(c):
    candidate=json.loads((META/'groups'/(c['group']+'.json')).read_text())
    extract(candidate,DATA/'source')


def prepare(c):
    path=META/'groups'/(c['group']+'.json')
    candidate=json.loads(path.read_text())
    # The reference extractor rewrites shared Zarr group metadata. Render only after
    # all download workers exit, so readers see complete metadata throughout.
    quality=DATA/'quality'/(c['group']+'.json')
    if quality.exists():
        old=json.loads(quality.read_text())
        if old['status']!='reference_valid':
            archive=DATA/'failed_attempts'
            archive.mkdir(exist_ok=True)
            quality.replace(archive/quality.name)
    assert (DATA/'source/downloads'/(c['group']+'.json')).is_file()
    row=prepare_one(candidate,str(DATA))
    print(c['group'],row['status'],row.get('error',''),flush=True)
    return row


def finalize():
    info=json.loads((META/'split.json').read_text())
    rows=[]
    for cat in CATEGORIES:
        subset=[]
        for c in info['candidates']:
            if c['category']!=cat:continue
            p=DATA/'quality'/(c['group']+'.json')
            if not p.exists():raise ValueError(f'Unprocessed candidate: {p}')
            r=json.loads(p.read_text())
            if r['status']!='reference_valid':continue
            assert r['asset'] in info['splits'][cat]['train'] and r['asset'] not in info['excluded_benchmark_ids']
            subset.append(r)
        assert len(subset)>=N_PER_CATEGORY,(cat,len(subset))
        rows+=subset[:N_PER_CATEGORY]
    assert len(set(r['asset'] for r in rows))==4*N_PER_CATEGORY
    excluded_meshes={json.loads((AUDIT/json.loads(p.read_text())['path']/'metadata.json').read_text())['canonical_mesh_sha256'] for p in (AUDIT/'results/vr_fair100_20261028/queue/alltracker').glob('*.json')}
    assert not ({r['canonical_mesh_sha256'] for r in rows}&excluded_meshes)
    write(META/'train.json',dict(assets=[r['asset'] for r in rows],clips=[Path(p).name for r in rows for p in r['paths']],
         category_counts=dict(Counter(r['category'] for r in rows)),split_sha256=sha(META/'split.json')))


if __name__=='__main__':
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=['plan','download','render','finalize'])
    p.add_argument('--shard',type=int,default=0)
    p.add_argument('--shards',type=int,default=1)
    p.add_argument('--workers',type=int,default=4)
    args=p.parse_args()
    if args.action=='plan':plan()
    elif args.action=='finalize':finalize()
    else:
        items=json.loads((META/'split.json').read_text())['candidates']
        with ProcessPoolExecutor(args.workers) as pool:
            list(pool.map(download if args.action=='download' else prepare,items[args.shard::args.shards]))
