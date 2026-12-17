"""CogVideoX matching features with the native recurrent AllTracker update head."""
import torch
from torch import nn
from torch.nn import functional as F

from train_wan_alltracker import Net, WanAllTracker
from vr_wan_alltracker import SlidingTracker


class CogVideoAllTracker(WanAllTracker):
    def __init__(self, encoder):
        Net.__init__(self, 16, init_weights=False)
        del self.cnn, self.dot_conv
        self.dit_fnet = encoder
        self.match = nn.Conv2d(encoder.feature_dim, self.dim, 1, bias=False)
        self.detail = nn.Sequential(nn.Conv2d(3, 32, 5, 2, 2), nn.ReLU(),
                                    nn.Conv2d(32, 64, 3, 2, 1), nn.ReLU(),
                                    nn.Conv2d(64, self.dim, 3, 2, 1))

    def get_fmaps(self, images_, B, T, sw, is_training):
        rgb = images_ * images_.new_tensor([.229,.224,.225])[None,:,None,None]
        rgb = rgb + images_.new_tensor([.485,.456,.406])[None,:,None,None]
        video = rgb.reshape(B,T,*rgb.shape[1:])
        # Match the upstream DiTracker encoder's 13-frame chunking and reference prefix.
        with torch.autocast('cuda', dtype=torch.bfloat16):
            if T > 13:
                parts = [self.dit_fnet(torch.cat((video[:,:1], video[:,i:i+13]), dim=1))
                         for i in range(0,T,13)]
                q,k = (torch.cat([chunk[:,1:] for chunk in maps], dim=1) for maps in zip(*parts))
            else:
                q,k = (maps[:,:T] for maps in self.dit_fnet(video))
        detail = self.detail(images_)
        def project(features):
            maps = self.match(features.flatten(0,1).float())
            maps = F.interpolate(maps, size=detail.shape[-2:], mode='bilinear', align_corners=False)
            return torch.cat((maps, detail),dim=1)
        self.anchor = project(q).unflatten(0,(B,T))[:,0]
        return project(k)


class SlidingCogVideoAllTracker(SlidingTracker, CogVideoAllTracker):
    def get_fmaps(self, images_, B, T, sw, is_training):
        if is_training:
            return CogVideoAllTracker.get_fmaps(self, images_, B, T, sw, is_training)
        return super().get_fmaps(images_, B, T, sw, is_training)
