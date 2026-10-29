"""One-off, explicitly authorized cleanup of 24 sensor caches and 5 ZIPs.

Run verify, pass the project test suite, then run delete. No recursive deletion.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
from datetime import datetime, timezone
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[3]
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT/'scripts'))
import numpy as np
import run_sample_baselines as sample


def digest(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
    return h.hexdigest()


def stamp(path):
    st=path.stat()
    return dict(device=st.st_dev,inode=st.st_ino,size=st.st_size,
                mtime_ns=st.st_mtime_ns,links=st.st_nlink,allocated_bytes=st.st_blocks*512)


def record(path):
    return dict(path=str(path.relative_to(ROOT)),sha256=digest(path),stat=stamp(path))


def save(name,data):
    (HERE/name).write_text(json.dumps(data,indent=2)+'\n')


def targets():
    paths=[]
    for kind in ['cloth','fabric']:
        for fps in [5,10,15,30]:
            clip=ROOT/f'results/3d_audit/sample_baselines/{kind}/{fps}fps/clip'
            paths.extend(clip/name for name in ['rgb.npy','sensor_depth.npy','sensor_mask.npy'])
    paths.extend(ROOT/f'results/weekly_progress_20261027_v{v}/Weekly_Progress_Package.zip' for v in range(1,6))
    return paths


class HashWriter:
    def __init__(self):self.hash=hashlib.sha256()
    def write(self,data):self.hash.update(data);return len(data)


def verify():
    selected=targets()
    assert len(selected)==29 and all(p.is_file() and not p.is_symlink() for p in selected)
    selected_set=set(selected)
    manifest=dict(status='VERIFYING',started_utc=datetime.now(timezone.utc).isoformat(),
                  operator_sha256=digest(Path(__file__)),targets=[record(p) for p in selected])
    assert all(r['stat']['links']==1 for r in manifest['targets'])
    save('manifest.json',manifest)
    expected={r['path']:r['sha256'] for r in manifest['targets']}
    proof=[]
    for kind,chunk in [('cloth',0),('fabric',14)]:
        base=ROOT/f'data/trackdeform_samples/input_data/{kind}/chunk_{chunk}'
        source=base/'rgbd.npz';source_sha=digest(source)
        with np.load(source) as raw:
            color=raw['color'][:300];depth=raw['depth'][:300]
        maskpath,key=('fg_mask.npz','fg_mask') if kind=='fabric' else ('fg_masks/masks.npz','masks')
        with np.load(base/maskpath) as masks:mask=masks[key][:300]
        for fps,stride in [(5,6),(10,3),(15,2),(30,1)]:
            clip=ROOT/f'results/3d_audit/sample_baselines/{kind}/{fps}fps/clip'
            meta=json.loads((clip/'metadata.json').read_text())
            assert meta['source_sha256']==source_sha
            assert meta['source_frame_ids']==list(range(0,300,stride))
            for name in ['rgb.npy','sensor_depth.npy','sensor_mask.npy']:
                if name=='rgb.npy':array=color[::stride,...,::-1].copy()
                elif name=='sensor_depth.npy':array=depth[::stride].astype(np.float32)*.001
                else:array=mask[::stride]
                sink=HashWriter();np.save(sink,array)
                rel=str((clip/name).relative_to(ROOT));rebuilt=sink.hash.hexdigest()
                assert rebuilt==expected[rel],f'Regenerated NPY differs: {rel}'
                proof.append(dict(path=rel,source_sha256=source_sha,regenerated_sha256=rebuilt,bit_exact=True))
                del array
        del color,depth,mask
        # Exercise the actual patched prepare() on real data, one clip at a time.
        original=ROOT/f'results/3d_audit/sample_baselines/{kind}/5fps/clip'
        with tempfile.TemporaryDirectory(prefix='restore_check_',dir=HERE) as temp:
            out=Path(temp);clip=out/'clip';clip.mkdir()
            for name in ['metadata.json','geometry.npz','queries.json','graph.npz']:
                shutil.copyfile(original/name,clip/name)
            protected={p.name:digest(p) for p in clip.iterdir()}
            sample.prepare(kind,out,6)
            assert all(digest(clip/name)==value for name,value in protected.items())
            for name in ['rgb.npy','sensor_depth.npy','sensor_mask.npy']:
                assert digest(clip/name)==expected[str((original/name).relative_to(ROOT))]
        print(f'{kind}: all 12 original NPYs exactly reproducible; actual prepare round-trip passed',flush=True)
    zip_proof=[]
    for v in range(1,6):
        root=ROOT/f'results/weekly_progress_20261027_v{v}'
        with ZipFile(root/'Weekly_Progress_Package.zip') as archive:
            for member in archive.infolist():
                if member.is_dir():continue
                relative=member.filename
                if v==1:relative=relative.removeprefix('weekly_progress_20261027/')
                retained=root/relative
                assert retained.resolve().is_relative_to(root.resolve())
                assert retained.is_file() and retained not in selected_set
                h=hashlib.sha256()
                with archive.open(member) as f:
                    for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
                value=h.hexdigest()
                assert digest(retained)==value,f'ZIP-only content: {member.filename}'
                zip_proof.append(dict(zip_version=v,member=member.filename,
                                      retained=str(retained.relative_to(ROOT)),sha256=value))
    protected_paths=set()
    for root in [ROOT/'results/3d_audit/sample_baselines',
                 *(ROOT/f'results/weekly_progress_20261027_v{v}' for v in range(1,11))]:
        protected_paths.update(p for p in root.rglob('*') if p.is_file() and p not in selected_set)
    for kind,chunk in [('cloth',0),('fabric',14)]:
        base=ROOT/f'data/trackdeform_samples/input_data/{kind}'
        protected_paths.add(base/f'chunk_{chunk}/rgbd.npz')
        protected_paths.add(base/f'chunk_{chunk}'/('fg_masks/masks.npz' if kind=='cloth' else 'fg_mask.npz'))
        protected_paths.add(base/'calibration/transform_ee_cam_world.npz')
    manifest.update(status='VERIFIED',completed_utc=datetime.now(timezone.utc).isoformat(),
                    regenerated_cache_proof=proof,zip_member_proof=zip_proof,
                    protected_files=[record(p) for p in sorted(protected_paths)],
                    sample_restore_sha256=digest(ROOT/'scripts/run_sample_baselines.py'))
    save('manifest.json',manifest)
    print('VERIFIED',len(proof),'cache files;',len(zip_proof),'ZIP members;',len(protected_paths),'protected files',flush=True)


def check_protected(rows,hash_content):
    for row in rows:
        path=ROOT/row['path']
        assert path.is_file() and stamp(path)==row['stat'],f'Protected file changed: {path}'
        if hash_content:assert digest(path)==row['sha256'],f'Protected hash changed: {path}'


def delete():
    manifest=json.loads((HERE/'manifest.json').read_text())
    assert manifest['status']=='VERIFIED'
    assert manifest['operator_sha256']==digest(Path(__file__))
    assert manifest['sample_restore_sha256']==digest(ROOT/'scripts/run_sample_baselines.py')
    assert json.loads((HERE/'tests_result.json').read_text())['exit_code']==0
    selected=targets()
    assert [str(p.relative_to(ROOT)) for p in selected]==[r['path'] for r in manifest['targets']]
    check_protected(manifest['protected_files'],hash_content=True)
    for path,row in zip(selected,manifest['targets']):
        assert path.is_file() and not path.is_symlink() and stamp(path)==row['stat']
        assert digest(path)==row['sha256']
    receipt=dict(started_utc=datetime.now(timezone.utc).isoformat(),
                 manifest_sha256=digest(HERE/'manifest.json'),deleted=[],status='DELETING')
    save('receipt.json',receipt)
    for path,row in zip(selected,manifest['targets']):
        assert stamp(path)==row['stat']
        path.unlink()
        receipt['deleted'].append(row['path']);save('receipt.json',receipt)
    assert all(not p.exists() for p in selected)
    check_protected(manifest['protected_files'],hash_content=True)
    receipt.update(status='COMPLETED',completed_utc=datetime.now(timezone.utc).isoformat(),
                   deleted_count=len(selected),
                   removed_allocated_bytes=sum(r['stat']['allocated_bytes'] for r in manifest['targets']),
                   protected_count=len(manifest['protected_files']),protected_hashes_unchanged=True)
    save('receipt.json',receipt)
    print(json.dumps(receipt),flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase',choices=['verify','delete'])
    args=parser.parse_args()
    {'verify':verify,'delete':delete}[args.phase]()
