"""Loading any Q/K extractor (teacher or student) by name, and plugging it into DiTallTracker in place of DiTFeatures."""
import torch
from torch import nn

from cogvideox_distill.common import amp_dtype
from cogvideox_distill.students import load_student
from cogvideox_distill.teacher import Teacher
from ditalltracker.net import DiTAllTracker, FusedConv
from nets.alltracker import Net


class Extractor(nn.Module):
    """Runs a teacher or student and returns fp32 [Q, K], each B,T,C,H/16,W/16. Students (fp32 weights) run under
    autocast. The teacher is already all fp16, and autocast would only run its VAE's GroupNorms in fp32 (+1.7 GiB)."""

    def __init__(self, model, autocast=True):
        super().__init__()
        self.model = model.eval().requires_grad_(False)
        self.autocast = autocast

    @torch.no_grad()
    def forward(self, images):
        with torch.autocast("cuda", amp_dtype(), enabled=self.autocast):
            return [x.float() for x in self.model(images)]


def load_extractor(spec):
    """"teacher" (released LoRA), "teacher:<lora>" (see teacher.lora_state), or a student checkpoint file."""
    if spec == "teacher" or spec.startswith("teacher:"):
        lora = spec.partition(":")[2] or "released"
        return Extractor(Teacher(lora=lora, dtype=torch.float16), autocast=False)
    return Extractor(load_student(spec))


class FeatureAllTracker(DiTAllTracker):
    """DiTAllTracker with any extractor as `self.dit`; the full CogVideoX-2B is never loaded."""

    def __init__(self, extractor):
        Net.__init__(self, 16)
        encoder = self.update_block.motion_encoder
        encoder.convc1 = FusedConv(encoder.convc1.in_channels, encoder.convc1.out_channels)
        self.dit = extractor

    def load_head(self, state):
        """Tracker weights from a DiTallTracker checkpoint; its CogVideoX LoRA weights (dit.*) are skipped."""
        missing, unexpected = self.load_state_dict({k: v for k, v in state.items() if not k.startswith("dit.")},
                                                   strict=False)
        missing = [k for k in missing if not k.startswith("dit.")]
        assert not missing and not unexpected, (missing, unexpected)
