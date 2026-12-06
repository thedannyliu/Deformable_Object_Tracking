"""Student feature extractors. Each maps images B,T,3,H,W in [0,1] to [Q, K], each B,T,64,H/16,W/16, like the teacher.

- TinyCog: CogVideoX-2B pruned in depth. A small CNN stem replaces the VAE encoder, and a few of blocks 0-16 are kept,
  initialised from the teacher (TinyFusion-style). Block 17 keeps only what Q and K need.
- FastQK: AllTracker's ConvNeXt encoder plus a small space-time transformer, trained from the teacher's Q/K alone.
"""
import math

import torch
import torch.nn.functional as F
from einops import rearrange
from torch import nn
from torch.utils.checkpoint import checkpoint

from ditalltracker.dit_features import HEAD, HEAD_DIM, LAYER, TIMESTEP, empty_prompt_embedding

IMAGENET_MEAN, IMAGENET_STD = (0.485, 0.456, 0.406), (0.229, 0.224, 0.225)


class ResBlock(nn.Module):
    def __init__(self, c):
        super().__init__()
        self.body = nn.Sequential(nn.GroupNorm(8, c), nn.SiLU(), nn.Conv2d(c, c, 3, padding=1),
                                  nn.GroupNorm(8, c), nn.SiLU(), nn.Conv2d(c, c, 3, padding=1))

    def forward(self, x):
        return x + self.body(x)


class Stem(nn.Module):
    """Pixels in [0,1] -> 16 x H/8 x W/8, trained to reproduce the teacher's scaled VAE latents (2.0M parameters)."""

    def __init__(self, widths=(64, 128, 192), out_channels=16):
        super().__init__()
        layers, c = [], 3
        for w in widths:
            layers += [nn.Conv2d(c, w, 3, stride=2, padding=1), ResBlock(w)]
            c = w
        self.body = nn.Sequential(*layers, ResBlock(c), nn.GroupNorm(8, c), nn.SiLU(), nn.Conv2d(c, out_channels, 1))

    def forward(self, images):
        return self.body(images * 2 - 1)


class QKHead(nn.Module):
    """The part of teacher block 17 that Q and K depend on: AdaLN at the fixed timestep, then to_q/to_k for the kept
    heads and their per-head LayerNorms. Q and K are per-token, so the attention, FFN and text tokens are not needed."""

    def __init__(self, block, temb, heads=(HEAD,)):
        super().__init__()
        shift, scale = block.norm1.linear(F.silu(temb)).chunk(6, dim=1)[:2]
        self.register_buffer("shift", shift.detach().clone())
        self.register_buffer("scale", scale.detach().clone())
        self.norm = block.norm1.norm
        rows = torch.cat([torch.arange(h * HEAD_DIM, (h + 1) * HEAD_DIM) for h in heads])
        self.to_q, self.to_k = (self.slice_rows(lin, rows) for lin in (block.attn1.to_q, block.attn1.to_k))
        self.norm_q, self.norm_k = block.attn1.norm_q, block.attn1.norm_k
        self.n_heads = len(heads)

    @staticmethod
    def slice_rows(linear, rows):
        out = nn.Linear(linear.in_features, len(rows), bias=linear.bias is not None)
        out.weight.data.copy_(linear.weight.data[rows])
        if linear.bias is not None:
            out.bias.data.copy_(linear.bias.data[rows])
        return out

    def forward(self, video):
        x = self.norm(video) * (1 + self.scale[:, None]) + self.shift[:, None]
        return [norm(proj(x).unflatten(-1, (self.n_heads, HEAD_DIM))).flatten(-2)  # B,N,heads*64
                for proj, norm in ((self.to_q, self.norm_q), (self.to_k, self.norm_k))]


class TinyCog(nn.Module):
    """Stem + CogVideoX patch embedding + the kept teacher blocks + QKHead(block 17)."""

    def __init__(self, transformer, prompt, keep=(0, 3, 6, 9, 12, 15), heads=(HEAD,)):
        """transformer: blocks 0..17 with the LoRA merged (teacher.load_transformer), in fp32."""
        super().__init__()
        assert max(keep) < LAYER, "block 17 is always used, through QKHead"
        self.keep = list(keep)
        self.stem = Stem()
        self.patch_embed = transformer.patch_embed
        with torch.no_grad():  # the timestep is fixed, so its embedding is a constant
            temb = transformer.time_embedding(transformer.time_proj(torch.tensor([TIMESTEP])).to(prompt.dtype))
        self.register_buffer("temb", temb)
        self.register_buffer("prompt", prompt, persistent=False)  # loaded from model_dir, as in the teacher
        self.blocks = nn.ModuleList(transformer.transformer_blocks[i] for i in keep)
        self.head = QKHead(transformer.transformer_blocks[LAYER], temb, heads)
        self.grad_checkpointing = False

    @classmethod
    def from_teacher_weights(cls, model_dir, lora, **kwargs):
        from cogvideox_distill.teacher import load_transformer
        transformer = load_transformer(model_dir, lora, torch.float32).requires_grad_(True)
        return cls(transformer, empty_prompt_embedding(model_dir).float(), **kwargs)

    def latents(self, images):
        B = images.shape[0]
        return self.stem(images.flatten(0, 1)).unflatten(0, (B, -1))

    def qk_from_latents(self, latents):
        B, T, _, h, w = latents.shape
        prompt = self.prompt.expand(B, -1, -1).to(latents.dtype)
        tokens = self.patch_embed(prompt, latents)
        text, video = tokens[:, :prompt.shape[1]], tokens[:, prompt.shape[1]:]
        temb = self.temb.expand(B, -1)
        for block in self.blocks:
            if self.grad_checkpointing and torch.is_grad_enabled():
                video, text, _, _ = checkpoint(block, video, text, temb, use_reentrant=False)
            else:
                video, text, _, _ = block(video, text, temb)
        return [rearrange(x, "b (t h w) c -> b t c h w", t=T, h=h // 2) for x in self.head(video)]

    def forward(self, images):
        return self.qk_from_latents(self.latents(images))


def sincos(n, dim, device):
    """1D sin-cos embedding, n x dim."""
    pos = torch.arange(n, device=device, dtype=torch.float32)[:, None]
    freq = torch.exp(torch.arange(0, dim, 2, device=device) * (-math.log(10000.0) / dim))
    return torch.cat([torch.sin(pos * freq), torch.cos(pos * freq)], dim=1)


class FastQK(nn.Module):
    """AllTracker's ConvNeXt (stride 8, 384 channels, from alltracker.pth) -> stride-16 tokens -> `depth` full
    space-time attention blocks -> Q and K with the teacher's per-head LayerNorm."""

    def __init__(self, alltracker_ckpt="checkpoints/alltracker.pth", width=384, depth=4, n_heads=6, out_heads=1):
        super().__init__()
        from nets.alltracker import Net
        net = Net(16)
        if alltracker_ckpt:
            net.load_state_dict(torch.load(alltracker_ckpt, map_location="cpu")["model"])
        self.cnn = net.cnn
        self.register_buffer("mean", torch.tensor(IMAGENET_MEAN).view(1, 3, 1, 1), persistent=False)
        self.register_buffer("std", torch.tensor(IMAGENET_STD).view(1, 3, 1, 1), persistent=False)
        self.down = nn.Conv2d(384, width, 2, stride=2)
        self.blocks = nn.ModuleList(
            nn.TransformerEncoderLayer(width, n_heads, 4 * width, dropout=0.0, activation="gelu", batch_first=True,
                                       norm_first=True) for _ in range(depth))
        self.norm = nn.LayerNorm(width)
        out = out_heads * HEAD_DIM
        self.to_q, self.to_k = nn.Linear(width, out), nn.Linear(width, out)
        self.norm_q, self.norm_k = nn.LayerNorm(HEAD_DIM, eps=1e-6), nn.LayerNorm(HEAD_DIM, eps=1e-6)
        self.width, self.out_heads = width, out_heads
        self.grad_checkpointing = False

    def pos_embed(self, T, h, w, device):
        """Sum of separate sin-cos embeddings for t, y and x, so any clip length and resolution works."""
        d = self.width
        return (sincos(T, d, device)[:, None, None] + sincos(h, d, device)[None, :, None]
                + sincos(w, d, device)[None, None, :]).flatten(0, 2)

    def forward(self, images):
        B, T, _, H, W = images.shape
        x = (images.flatten(0, 1) - self.mean) / self.std
        x = self.down(self.cnn(x))  # B*T, width, H/16, W/16
        h, w = x.shape[-2:]
        x = rearrange(x, "(b t) c h w -> b (t h w) c", b=B) + self.pos_embed(T, h, w, x.device).to(x.dtype)
        for block in self.blocks:
            if self.grad_checkpointing and torch.is_grad_enabled():
                x = checkpoint(block, x, use_reentrant=False)
            else:
                x = block(x)
        x = self.norm(x)
        qk = [norm(proj(x).unflatten(-1, (self.out_heads, HEAD_DIM))).flatten(-2)
              for proj, norm in ((self.to_q, self.norm_q), (self.to_k, self.norm_k))]
        return [rearrange(y, "b (t h w) c -> b t c h w", t=T, h=h) for y in qk]


STUDENTS = {"tinycog": TinyCog, "fastqk": FastQK}


def build_student(name, model_dir="checkpoints/cogvideox-2b", lora="released", **kwargs):
    """TinyCog starts from the teacher's weights, so it needs the same LoRA as the teacher."""
    if name == "tinycog":
        return TinyCog.from_teacher_weights(model_dir, lora, **kwargs)
    return FastQK(**kwargs)


def save_student(path, name, model, config, extra=None):
    torch.save({"student": name, "config": config, "model": model.state_dict(), **(extra or {})}, path)


def load_student(path, model_dir="checkpoints/cogvideox-2b"):
    """A trained student, from its checkpoint alone (TinyCog's architecture is rebuilt without the teacher weights)."""
    ckpt = torch.load(path, map_location="cpu")
    if ckpt["student"] == "tinycog":
        model = TinyCog.from_teacher_weights(model_dir, None, **ckpt["config"])
    else:
        model = FastQK(alltracker_ckpt=None, **ckpt["config"])
    model.load_state_dict(ckpt["model"])
    return model.eval()
