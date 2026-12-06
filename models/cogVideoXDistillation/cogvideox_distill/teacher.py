"""The distillation teacher: DiTracker's CogVideoX-2B Q/K features, built for inference only.

Same features as DiTallTracker's DiTFeatures (layer 17, head 2, timestep 19, empty prompt, each frame VAE-encoded on
its own), with less memory: only blocks 0-17 are kept, the VAE decoder and the unused output layers are dropped, the
LoRA is merged into the weights, and everything runs in one half-precision dtype.
"""
from pathlib import Path

import torch
from diffusers import AutoencoderKLCogVideoX
from einops import rearrange
from peft import LoraConfig, get_peft_model, set_peft_model_state_dict
from safetensors.torch import load_file
from torch import nn

from ditalltracker.cogvideox_transformer import CogVideoXTransformer3DModel
from ditalltracker.dit_features import HEAD, LAYER, TIMESTEP, empty_prompt_embedding

RELEASED_LORA = "external/DiTracker/checkpoint/pytorch_lora_weights.safetensors"


def lora_targets(last_layer):
    """DiTracker's LoRA: q/k/v/out in blocks before the hooked one, q/k in the hooked block."""
    return [f"transformer_blocks.{i}.attn1.{m}" for i in range(last_layer + 1)
            for m in (["to_q", "to_k", "to_v", "to_out.0"] if i < last_layer else ["to_q", "to_k"])]


def lora_state(spec):
    """LoRA weights, keyed as in DiTracker's release with "transformer." removed. spec is None, "released",
    a .safetensors file, or a DiTallTracker checkpoint file or run folder (e.g. checkpoints/ditalltracker/lora_8h)."""
    if spec in (None, "none"):
        return None
    spec = RELEASED_LORA if spec == "released" else spec
    if str(spec).endswith(".safetensors"):
        return {k.removeprefix("transformer."): v for k, v in load_file(spec).items()}
    path = Path(spec)
    if path.is_dir():
        path = max(path.glob("model-*.pth"))  # zero-padded step numbers
    state = torch.load(path, map_location="cpu")["model"]
    return {k.removeprefix("dit.transformer.").replace(".default", ""): v for k, v in state.items() if "lora_" in k}


def load_transformer(model_dir, lora, dtype, last_layer=LAYER):
    """CogVideoX-2B blocks 0..last_layer with the LoRA (see lora_state) merged in, on the CPU."""
    transformer = CogVideoXTransformer3DModel.from_pretrained(model_dir, subfolder="transformer", torch_dtype=dtype)
    transformer.transformer_blocks = transformer.transformer_blocks[:last_layer + 1]
    transformer.norm_final = transformer.norm_out = transformer.proj_out = None  # never run (see forward)
    lora = lora_state(lora)
    if lora is None:
        return transformer.requires_grad_(False)
    model = get_peft_model(transformer, LoraConfig(r=128, lora_alpha=64, target_modules=lora_targets(last_layer)))
    result = set_peft_model_state_dict(model, lora)
    missing = [k for k in result.missing_keys if "lora_" in k]
    assert not missing and not result.unexpected_keys, (missing, result.unexpected_keys)
    return model.merge_and_unload().to(dtype).requires_grad_(False)


class Teacher(nn.Module):
    """images B,T,3,H,W in [0,1] -> [Q, K], each B,T,64*len(heads),H/16,W/16."""

    def __init__(self, model_dir="checkpoints/cogvideox-2b", lora="released", dtype=torch.float16,
                 heads=(HEAD,), vae_batch=4):
        super().__init__()
        self.dtype, self.heads, self.vae_batch = dtype, list(heads), vae_batch
        self.register_buffer("prompt", empty_prompt_embedding(model_dir).to(dtype), persistent=False)
        self.vae = AutoencoderKLCogVideoX.from_pretrained(model_dir, subfolder="vae", torch_dtype=dtype)
        self.vae.decoder = None
        self.vae.enable_tiling()  # as DiTracker, whose LoRA was trained with it
        self.vae.requires_grad_(False)
        self.transformer = load_transformer(model_dir, lora, dtype)
        self.eval()

    @torch.no_grad()
    def latents(self, images):
        """B,T,3,H,W in [0,1] -> scaled VAE latent means, B,T,16,H/8,W/8. Frames are encoded as 1-frame videos."""
        x = rearrange(images, "b t c h w -> (b t) c 1 h w").to(self.dtype)
        latents = torch.cat([self.vae.encode(x[i:i + self.vae_batch]).latent_dist.mode()
                             for i in range(0, len(x), self.vae_batch)])
        return rearrange(latents * self.vae.config.scaling_factor, "(b t) c 1 h w -> b t c h w", b=images.shape[0])

    @torch.no_grad()
    def qk_from_latents(self, latents):
        B, T, _, h, w = latents.shape
        _, queries, keys = self.transformer(
            hidden_states=latents.to(self.dtype),
            encoder_hidden_states=self.prompt.expand(B, -1, -1),
            timestep=torch.full((B,), TIMESTEP, device=latents.device),
            return_dict=False,
            layer_hooks=[LAYER],
        )
        return [rearrange(x[LAYER][:, self.heads], "b n (t h w) c -> b t (n c) h w", t=T, h=h // 2)
                for x in (queries, keys)]

    def forward(self, images):
        return self.qk_from_latents(self.latents(images))
