"""AllTracker with a second matching cost, computed from CogVideoX Q/K features."""
import torch
import torch.nn.functional as F
from torch import nn

from ditalltracker.dit_features import HEAD_DIM, DiTFeatures
from nets.alltracker import Net
from nets.blocks import CorrBlock

CHUNK = 12  # frames per DiT pass, besides the prepended frame 0


class CorrBlock32(CorrBlock):
    """CorrBlock with its volume in fp32. In bf16, grid_sample makes and keeps an fp32 copy on every iteration."""

    def __init__(self, *args):
        super().__init__(*args)
        self.corr_pyramid = [c.float() for c in self.corr_pyramid]


class DiTCorrBlock(CorrBlock32):
    """Q.K cost with a softmax over each level's window, as in DiTracker."""

    def __call__(self, coords):
        corr = super().__call__(coords)
        return corr.unflatten(1, (self.num_levels, -1)).softmax(dim=2).flatten(1, 2)


class FusedConv(nn.Conv2d):
    """AllTracker's `convc1` (same parameter names) plus a zero-initialised branch for the DiT cost."""

    def __init__(self, in_channels, out_channels):
        super().__init__(in_channels, out_channels, 1)
        self.convc1_dit = nn.Conv2d(in_channels, out_channels, 1)
        nn.init.zeros_(self.convc1_dit.weight)
        nn.init.zeros_(self.convc1_dit.bias)

    def forward(self, corr):
        corr, dit_corr = corr.chunk(2, dim=1)
        return super().forward(corr) + self.convc1_dit(dit_corr)


class DiTAllTracker(Net):
    def __init__(self, model_dir, lora_path=None):
        super().__init__(16)
        encoder = self.update_block.motion_encoder
        encoder.convc1 = FusedConv(encoder.convc1.in_channels, encoder.convc1.out_channels)
        self.dit = DiTFeatures(model_dir, lora_path)

    def get_fmaps(self, images_, B, T, sw, is_training):
        """AllTracker's feature maps with Q and K appended, so each frame carries 256 + 64 + 64 channels."""
        fmaps = super().get_fmaps(images_, B, T, sw, is_training)
        mean, std = (images_.new_tensor(x).view(1, 3, 1, 1)
                     for x in ([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]))
        images = (images_ * std + mean).unflatten(0, (B, T))  # undo AllTracker's normalisation
        qk = []
        for t in range(0, T, CHUNK):
            chunk = torch.cat([images[:, :1], images[:, t:t + CHUNK]], dim=1).to(fmaps.device)
            qk.append(torch.cat(self.dit(chunk), dim=2)[:, 1:])
        qk = F.interpolate(torch.cat(qk, dim=1).flatten(0, 1), scale_factor=2, mode="bilinear")
        return torch.cat([fmaps, qk.to(fmaps.dtype)], dim=1)

    def forward_window(self, fmap1_single, fmaps2, *args, **kwargs):
        """Q is taken from the anchor frame only, and K from the target frames only."""
        S = fmaps2.shape[1]
        fmap1, q, _ = fmap1_single.split([self.dim * 2, HEAD_DIM, HEAD_DIM], dim=1)
        fmaps2, _, k = fmaps2.split([self.dim * 2, HEAD_DIM, HEAD_DIM], dim=2)

        def per_frame(anchor):
            return anchor.repeat_interleave(S, dim=0)

        image_corr = CorrBlock32(per_frame(fmap1), fmaps2.flatten(0, 1), self.corr_levels, self.corr_radius)
        dit_corr = DiTCorrBlock(per_frame(q), k.flatten(0, 1), self.corr_levels, self.corr_radius)
        return super().forward_window(
            fmap1, fmaps2, *args, **kwargs,
            corr_fn=lambda coords: torch.cat([image_corr(coords), dit_corr(coords)], dim=1))

    def forward_sliding(self, images, iters=4, sw=None, is_training=False):
        # upstream's version encodes frame 0 alone, so the DiT would see it without its neighbours
        return self.forward(images, iters=iters, sw=sw, is_training=is_training)

    def state_dict(self, *args, **kwargs):
        """Leaves out the frozen CogVideoX weights, which are always loaded from `model_dir`."""
        state = super().state_dict(*args, **kwargs)
        return {k: v for k, v in state.items() if not k.startswith("dit.") or "lora_" in k}

    def load_weights(self, state):
        """Loads a full checkpoint, or AllTracker weights (the DiT cost branch and LoRA then keep their init)."""
        missing, unexpected = self.load_state_dict(state, strict=False)
        missing = [k for k in missing if not k.startswith("dit.") and "convc1_dit" not in k]
        assert not missing and not unexpected, (missing, unexpected)
