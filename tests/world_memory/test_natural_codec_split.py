"""AE leakage checks must ignore action differences when images are identical."""
from pathlib import Path
import sys
import hashlib
import numpy as np
import pytest

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.core import write_json,sha256
from scripts.world_memory.natural_training_data import combine


def test_same_AE_sequence_cannot_cross_splits_with_different_actions(tmp_path):
    manifests={}
    rgb=np.full((160,128,128,3),73,np.uint8)
    for split,seed,value in [('train',42000,0.),('val',43000,1.)]:
        folder=tmp_path/split;folder.mkdir()
        controls=np.full((160,6),value,np.float32)
        np.savez_compressed(folder/'episode.npz',rgb_observed=rgb,robot_actions=controls,source_frame_ids=np.arange(160),timestamps=(np.arange(160)+1)*.1)
        source=dict(split=split,seed=seed,kind='rope',output=str(folder),source_group=split,
                    input_float32_fingerprint=hashlib.sha256(rgb.tobytes()+controls.tobytes()).hexdigest(),
                    rgb_sequence_sha256=hashlib.sha256(rgb.tobytes()).hexdigest())
        write_json(folder/'metadata.json',dict(episode_sha256=sha256(folder/'episode.npz'),rgb_sequence_sha256=source['rgb_sequence_sha256'],
                   input_float32_fingerprint=source['input_float32_fingerprint'],source_group=split,split=split,kind='rope',physical_seed=seed))
        path=tmp_path/(split+'_manifest.json');write_json(path,dict(status='completed_observation_export',planned_sources=1,sources=[source]));manifests[split]=[str(path)]
    config=tmp_path/'config.json';write_json(config,dict(cohort_manifests=manifests,splits=dict(train=dict(sources=1,seed_start=42000),val=dict(sources=1,seed_start=43000))))
    with pytest.raises(AssertionError,match='AE-only RGB sequences'):
        combine(config,tmp_path/'combined')
    # A genuinely different validation sequence is accepted after byte-level readback.
    val=tmp_path/'val';rgb[:]=74;controls=np.ones((160,6),np.float32)
    np.savez_compressed(val/'episode.npz',rgb_observed=rgb,robot_actions=controls,source_frame_ids=np.arange(160),timestamps=(np.arange(160)+1)*.1)
    from scripts.world_memory.core import read_json
    declaration=read_json(tmp_path/'val_manifest.json');source=declaration['sources'][0]
    source['rgb_sequence_sha256']=hashlib.sha256(rgb.tobytes()).hexdigest();source['input_float32_fingerprint']=hashlib.sha256(rgb.tobytes()+controls.tobytes()).hexdigest()
    write_json(tmp_path/'val_manifest.json',declaration)
    meta=read_json(val/'metadata.json');meta.update(episode_sha256=sha256(val/'episode.npz'),rgb_sequence_sha256=source['rgb_sequence_sha256'],input_float32_fingerprint=source['input_float32_fingerprint']);write_json(val/'metadata.json',meta)
    combine(config,tmp_path/'distinct_combined')
    assert read_json(tmp_path/'distinct_combined/manifest.json')['status']=='completed_codec_dataset'
