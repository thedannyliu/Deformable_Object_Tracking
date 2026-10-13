"""Selective range extraction from official split ZIP; no full 137GB archive download."""
import argparse,concurrent.futures,hashlib,json,mmap,struct,time,zlib
from pathlib import Path
import requests
from event_diagnostics import sha,read_json,write_json


def fetch_subset(inventory,archive_inventory,out,assets=10,frames=32,exclude_assets=(),type_limits=None):
    meta=read_json(inventory);files=read_json(archive_inventory);files=sorted([x for x in files if '.z' in x['path']],key=lambda x: int(x['path'].rsplit('.z',1)[1]) if not x['path'].endswith('.zip') else 99999)
    base='https://huggingface.co/datasets/robotflow/vr-folding/resolve/'+meta['sha']+'/'
    out.mkdir(parents=True,exist_ok=True);cache=out/'central';cache.mkdir(exist_ok=True)
    # EOCD metadata from current pinned release: central directory starts disk264 offset383229242.
    tail=requests.get(base+files[-1]['path'],headers={'Range':'bytes=-65536'},timeout=60);tail.raise_for_status();b=tail.content;p=b.rfind(b'PK\x05\x06');eocd=struct.unpack('<4s4H2LH',b[p:p+22]);start_disk=eocd[2];total=eocd[5];offset=eocd[6]
    if start_disk>=len(files) or total==0xFFFFFFFF:raise ValueError('Unsupported ZIP metadata layout')
    def ranged(disk,start,size):
        f=files[disk];url=base+f['path'];pieces=[]
        while size:
            take=min(size,f['size']-start)
            for attempt in range(3):
                try:
                    r=requests.get(url,headers={'Range':f'bytes={start}-{start+take-1}'},timeout=90);r.raise_for_status()
                    assert r.status_code==206 and len(r.content)==take
                    pieces.append(r.content);break
                except Exception:
                    if attempt==2:raise
            size-=take;disk+=1;start=0
            if size:f=files[disk];url=base+f['path']
        return b''.join(pieces)
    chunks=[];left=total;disk=start_disk
    while left:
        remaining=min(files[disk]['size']-offset,left)
        for i in range(0,remaining,16*2**20):chunks.append((disk,offset+i,min(16*2**20,remaining-i)))
        left-=remaining;disk+=1;offset=0
    def getchunk(pair):
        index,c=pair;p=cache/f'{index:04d}.bin'
        if not p.exists():p.write_bytes(ranged(*c))
        return p
    with concurrent.futures.ThreadPoolExecutor(6) as pool:paths=list(pool.map(getchunk,enumerate(chunks)))
    central=out/'central_directory.bin'
    if not central.exists():
        with central.open('wb') as f:
            for p in paths:f.write(p.read_bytes())
    # Select first assets in central-directory order, metadata-only; one motion per asset.
    groups=[];entries=[];chosen_asset={};samples={};exclude_assets=set(exclude_assets);type_counts={}
    with central.open('rb') as f:
        b=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ);p=0
        while p+46<=len(b):
            if b[p:p+4]!=b'PK\x01\x02':break
            v=struct.unpack('<4s6H3L5H2L',b[p:p+46]);n,e,c=v[10:13];name=b[p+46:p+46+n].decode();p+=46+n+e+c
            if '/samples/' not in name or '/mesh/' not in name:continue
            sample=name.split('/samples/')[1].split('/')[0];group=sample.rsplit('_',1)[0];asset=sample.split('_')[0]
            garment=group.split('_')[1]
            if asset in exclude_assets:continue
            if type_limits is not None and (garment not in type_limits or (asset not in chosen_asset and type_counts.get(garment,0)>=type_limits[garment])):continue
            if asset not in chosen_asset and len(chosen_asset)<assets:chosen_asset[asset]=group;groups.append(group);type_counts[garment]=type_counts.get(garment,0)+1
            if chosen_asset.get(asset)!=group:continue
            leaf=name.split('/mesh/')[1]
            if not any(leaf.startswith(k+'/') for k in ['cloth_verts','cloth_faces_tri','cloth_nocs_verts']):continue
            if name.endswith('/'):continue
            row=dict(name=name,sample=sample,group=group,method=v[4],crc32=v[7],compressed_size=v[8],size=v[9],disk=v[13],offset=v[16]);entries.append(row);samples.setdefault(group,set()).add(sample)
        b.close()
    selected={g:sorted(samples[g])[:frames] for g in groups};entries=[x for x in entries if x['sample'] in selected[x['group']]]
    write_json(out/'selection.json',dict(revision=meta['sha'],groups=groups,selection=f'first{assets} eligible unique asset IDs in ZIP central order, first motion per asset, first{frames} sorted exported frames; no scores',excluded_assets=sorted(exclude_assets),garment_type_limits=type_limits,type_counts=type_counts,samples=selected,entries=entries,central_sha256=sha(central)))
    blocks={}
    for x in entries:
        # Coalesce nearby ZIP local entries into 2MiB source ranges.
        size=x['compressed_size']+30+len(x['name'].encode())+65536
        start=x['offset']//(2**21)*2**21;key=(x['disk'],start);blocks.setdefault(key,[]).append(x)
    def extract(item):
        (disk,start),rows=item;end=max(x['offset']+30+len(x['name'].encode())+x['compressed_size']+4096 for x in rows);raw=ranged(disk,start,end-start)
        for x in rows:
            local=x['offset']-start;header=struct.unpack('<4s5H3L2H',raw[local:local+30]);assert header[0]==b'PK\x03\x04';n,e=header[-2:];compressed=raw[local+30+n+e:local+30+n+e+x['compressed_size']];content=zlib.decompress(compressed,-15) if x['method']==8 else compressed
            assert len(content)==x['size'] and zlib.crc32(content)==x['crc32']
            p=out/'extracted'/x['name'];p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(content)
    with concurrent.futures.ThreadPoolExecutor(6) as pool:list(pool.map(extract,blocks.items()))
    # Add only group metadata; numeric arrays are exactly released ZIP members.
    for p in (out/'extracted').rglob('.zarray'):
        for parent in p.parent.parents:
            if parent==out/'extracted':break
            if not (parent/'.zgroup').exists():(parent/'.zgroup').write_text('{"zarr_format":2}')
    write_json(out/'download.json',dict(revision=meta['sha'],central_bytes=total,selected_entries=len(entries),selected_assets=len(groups),source_ranges=len(blocks),archive_source='official HF split ZIP, pinned revision',numeric_crc_verified=True,files={str(p.relative_to(out)):sha(p) for p in (out/'extracted').rglob('*') if p.is_file()}))
    print('VR SELECTIVE COMPLETE',len(groups),len(entries),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--inventory',type=Path,required=True);p.add_argument('--archive-inventory',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--assets',type=int,default=10);p.add_argument('--frames',type=int,default=32);p.add_argument('--exclude-assets',nargs='*',default=[]);p.add_argument('--type-limits',type=json.loads);a=p.parse_args();fetch_subset(a.inventory,a.archive_inventory,a.output,a.assets,a.frames,a.exclude_assets,a.type_limits)
