"""The non-privileged control must decode the preceding observation, with target RNG."""
from pathlib import Path
import sys
import numpy as np
import torch

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from scripts.world_memory.partial_codec import codec_sequences


def test_persistence_uses_previous_latent_and_current_decoder_rng():
    class Fake:
        def __init__(self):self.encoded=[];self.calls=[]
        def encode(self,image):
            self.encoded.append(int(image[0,0,0]));return torch.tensor([[[[float(image[0,0,0])]]]])
        def decode(self,latent,seed,frame):
            value=float(latent.item());self.calls.append((value,seed,frame))
            return np.full((2,2,3),value+frame/100)
    adapter=Fake();images=np.stack([np.full((2,2,3),v,np.uint8) for v in [10,20,90]])
    current,previous,latents=codec_sequences(adapter,images,7)
    assert adapter.encoded==[10,20,90]
    assert adapter.calls==[(10.,7,0),(20.,7,1),(10.,7,1),(90.,7,2),(20.,7,2)]
    np.testing.assert_allclose(previous[:,0,0,0],[10.01,20.02])
    np.testing.assert_allclose(current[:,0,0,0],[10.,20.01,90.02])
    assert latents.shape==(3,1,1,1)
