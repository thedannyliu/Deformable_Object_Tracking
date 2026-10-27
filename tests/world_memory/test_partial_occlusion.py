"""Causal timing regression for the observation-update protocol (no GPU needed)."""
from collections import Counter
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace

import numpy as np
import torch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory import partial_occlusion as pilot
from scripts.world_memory.core import write_json


def test_current_image_cannot_change_already_saved_prediction(tmp_path,monkeypatch):
    class Adapter:
        def __init__(self,task):
            self.counts=Counter();self.metadata={'checkpoint_sha256':'ckpt','config_sha256':'cfg'}
        def encode(self,image):
            self.counts['encoder']+=1
            return torch.full((1,1,1,1),float(image.mean()/255))
        def step(self,bank,actions,seed,frame):
            self.counts['dynamics']+=1
            assert len(actions)==bank.shape[1]+1
            return bank[:,-1:].clone()
        def decode(self,z,seed,frame):
            self.counts['decoder']+=3
            return np.full((128,128,3),float(z.mean()),np.float32)
    module=ModuleType('scripts.world_memory.iws');module.IWSAdapter=Adapter
    monkeypatch.setitem(sys.modules,'scripts.world_memory.iws',module)
    monkeypatch.setattr(torch.cuda,'synchronize',lambda:None)
    from scripts.world_memory import data
    rgb=np.full((4,128,128,3),40,np.uint8)
    episode=SimpleNamespace(rgb=rgb,conditioning=np.zeros((4,4),np.float32),
                            timestamps=np.arange(4),metadata={'synthetic':'timing_fixture'})
    monkeypatch.setattr(data,'load_episode',lambda *args:episode)
    manifest={'config':{'history':9,'seed':0},'code':pilot.code_version(),
              'sources':{'4':episode.metadata},'models':{'checkpoints/best.ckpt':'ckpt','.hydra/config.yaml':'cfg'},
              'cases':[dict(id='fixture',episode=4,frames=4,condition='p1_clean',bounds_y=None)]}
    predictions=[]
    for trial in range(2):
        root=tmp_path/str(trial);write_json(root/'manifest.json',manifest)
        if trial:rgb[2]=240
        pilot.run(root/'manifest.json',0,1)
        predictions.append(np.load(root/'runs/fixture/predicted_rgb.npy'))
    assert np.array_equal(predictions[0][:3],predictions[1][:3])
    assert not np.array_equal(predictions[0][3],predictions[1][3])


def test_mask_is_copy_and_preserves_all_uncovered_pixels():
    original=np.arange(128*128*3,dtype=np.uint8).reshape(128,128,3)
    before=original.copy();masked=pilot.mask_image(original,[47,73])
    assert np.array_equal(original,before)
    assert np.array_equal(masked[:47],original[:47])
    assert np.array_equal(masked[73:],original[73:])
    assert not masked[47:73].any()


def test_color_proxy_keeps_time_axis_and_rejects_black_or_orange():
    rgb=np.array([[[[200,60,180],[0,0,0],[255,120,0]]]],np.uint8)
    proxy=pilot.object_proxy(rgb)
    assert proxy.shape==(1,1,3)
    assert proxy.tolist()==[[[True,False,False]]]
