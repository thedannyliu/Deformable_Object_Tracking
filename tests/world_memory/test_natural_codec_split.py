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
    rgb=np.full((2,4,4,3),73,np.uint8)
    for split,seed,value in [('train',42000,0.),('val',43000,1.)]:
        folder=tmp_path/split;folder.mkdir()
        controls=np.full((2,6),value,np.float32)
        np.savez_compressed(folder/'episode.npz',rgb_observed=rgb,robot_actions=controls)
        write_json(folder/'metadata.json',dict(episode_sha256=sha256(folder/'episode.npz')))
        source=dict(split=split,seed=seed,kind='rope',output=str(folder),source_group=split,
                    input_float32_fingerprint=hashlib.sha256(rgb.tobytes()+controls.tobytes()).hexdigest(),
                    rgb_sequence_sha256=hashlib.sha256(rgb.tobytes()).hexdigest())
        path=tmp_path/(split+'_manifest.json');write_json(path,dict(status='completed_observation_export',planned_sources=1,sources=[source]));manifests[split]=[str(path)]
    config=tmp_path/'config.json';write_json(config,dict(cohort_manifests=manifests,splits=dict(train=dict(sources=1,seed_start=42000),val=dict(sources=1,seed_start=43000))))
    with pytest.raises(AssertionError,match='AE-only RGB sequences'):
        combine(config,tmp_path/'combined')
