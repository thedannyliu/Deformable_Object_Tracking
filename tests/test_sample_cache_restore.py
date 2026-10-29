"""Integrity checks for restoring pruned, derived sensor caches."""
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import run_sample_baselines as sample


def source_fixture(tmp_path,monkeypatch,kind):
    monkeypatch.setattr(sample,'ROOT',tmp_path)
    chunk=0 if kind=='cloth' else 14
    base=tmp_path/f'data/trackdeform_samples/input_data/{kind}/chunk_{chunk}'
    base.mkdir(parents=True)
    color=np.arange(300*2*3*3,dtype=np.uint16).reshape(300,2,3,3).astype(np.uint8)
    depth=np.arange(300*2*3,dtype=np.uint16).reshape(300,2,3)
    masks=(depth%3==0).astype(np.uint8)
    np.savez_compressed(base/'rgbd.npz',color=color,depth=depth)
    maskpath,key=('fg_mask.npz','fg_mask') if kind=='fabric' else ('fg_masks/masks.npz','masks')
    (base/maskpath).parent.mkdir(exist_ok=True)
    np.savez_compressed(base/maskpath,**{key:masks})
    out=tmp_path/'saved_result';clip=out/'clip';clip.mkdir(parents=True)
    meta=dict(source_sha256=sample.sha(base/'rgbd.npz'),frames=50,
              source_frame_ids=list(range(0,300,6)),working_wh=[3,2])
    (clip/'metadata.json').write_text(json.dumps(meta))
    np.savez_compressed(clip/'geometry.npz',preserved=np.array([42]))
    (clip/'queries.json').write_text('[{"point_id":"original-material-point"}]')
    (clip/'graph.npz').write_bytes(b'unchanged graph fixture')
    return out,clip,color,depth,masks


@pytest.mark.parametrize('kind',['cloth','fabric'])
def test_prepare_restores_only_missing_arrays_and_preserves_evidence(tmp_path,monkeypatch,kind):
    out,clip,color,depth,masks=source_fixture(tmp_path,monkeypatch,kind)
    # A present cache and all scientific outputs must remain byte-for-byte intact.
    np.save(clip/'rgb.npy',color[:300:6,...,::-1].copy())
    before={p.name:p.read_bytes() for p in clip.iterdir()}
    assert sample.prepare(kind,out,6)==clip
    for name,value in before.items():assert (clip/name).read_bytes()==value
    np.testing.assert_array_equal(np.load(clip/'sensor_depth.npy'),depth[:300:6].astype(np.float32)*.001)
    np.testing.assert_array_equal(np.load(clip/'sensor_mask.npy'),masks[:300:6])
    assert not list(clip.glob('.*.tmp'))
    complete={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in clip.iterdir()}
    sample.prepare(kind,out,6)
    assert complete=={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in clip.iterdir()}


@pytest.mark.parametrize('mismatch',['source','stride'])
def test_restore_rejects_source_or_frame_mapping_mismatch_before_writing(tmp_path,monkeypatch,mismatch):
    out,clip,*_=source_fixture(tmp_path,monkeypatch,'cloth')
    meta=json.loads((clip/'metadata.json').read_text())
    meta['source_sha256' if mismatch=='source' else 'source_frame_ids']='wrong'
    (clip/'metadata.json').write_text(json.dumps(meta))
    with pytest.raises(ValueError,match='SHA256|source-frame'):
        sample.prepare('cloth',out,6)
    assert not list(clip.glob('*.npy'))
