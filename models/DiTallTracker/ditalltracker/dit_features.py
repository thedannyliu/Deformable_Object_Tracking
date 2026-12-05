"""Q/K attention features from a frozen CogVideoX-2B with DiTracker's LoRA (DiTracker's VDMEncoder, trimmed)."""
from pathlib import Path

import torch
from diffusers import AutoencoderKLCogVideoX
from einops import rearrange
from peft import LoraConfig, get_peft_model, set_peft_model_state_dict
from safetensors.torch import load_file
from torch import nn
from transformers import AutoTokenizer, T5EncoderModel

from ditalltracker.cogvideox_transformer import CogVideoXTransformer3DModel

LAYER, HEAD, HEAD_DIM = 17, 2, 64
TIMESTEP = 19


def empty_prompt_embedding(model_dir):
    """T5-XXL is 9.5 GB, so its embedding of "" is computed once and cached next to the weights."""
    cache = Path(model_dir) / "empty_prompt_embedding.pt"
    if not cache.exists():
        tokens = AutoTokenizer.from_pretrained(model_dir, subfolder="tokenizer")(
            "", padding="max_length", max_length=226, truncation=True, return_tensors="pt").input_ids
        t5 = T5EncoderModel.from_pretrained(
            model_dir, subfolder="text_encoder", torch_dtype=torch.bfloat16, device_map="cuda")
        with torch.no_grad():
            torch.save(t5(tokens.cuda())[0].cpu(), cache)
        del t5
        torch.cuda.empty_cache()
    return torch.load(cache)


class DiTFeatures(nn.Module):
    def __init__(self, model_dir, lora_path=None):
        super().__init__()
        self.register_buffer("prompt", empty_prompt_embedding(model_dir), persistent=False)

        self.vae = AutoencoderKLCogVideoX.from_pretrained(model_dir, subfolder="vae")
        self.vae.decoder = None
        self.vae.enable_tiling()  # as in DiTracker, which the released LoRA was trained with
        self.vae.requires_grad_(False)

        transformer = CogVideoXTransformer3DModel.from_pretrained(
            model_dir, subfolder="transformer", torch_dtype=torch.bfloat16)
        transformer.transformer_blocks = transformer.transformer_blocks[:LAYER + 1]
        transformer.enable_gradient_checkpointing()
        targets = [f"transformer_blocks.{i}.attn1.{m}" for i in range(LAYER + 1)
                   for m in (["to_q", "to_k", "to_v", "to_out.0"] if i < LAYER else ["to_q", "to_k"])]
        # peft keeps the LoRA weights in fp32, so small learning rates are not rounded away in bf16
        self.transformer = get_peft_model(transformer, LoraConfig(r=128, lora_alpha=64, target_modules=targets))
        if lora_path is not None:
            lora = {k.removeprefix("transformer."): v for k, v in load_file(lora_path).items()}
            result = set_peft_model_state_dict(self.transformer, lora)
            missing = [k for k in result.missing_keys if "lora_" in k]
            assert not missing and not result.unexpected_keys, (missing, result.unexpected_keys)

    def forward(self, images):
        """images: B,T,3,H,W in [0,1] (what DiTracker feeds the VAE). Returns Q and K, each B,T,64,H/16,W/16."""
        B, T, _, H, W = images.shape
        with torch.autocast("cuda", torch.bfloat16):
            with torch.no_grad():  # each frame is encoded on its own
                latents = self.vae.encode(rearrange(images, "b t c h w -> (b t) c 1 h w")).latent_dist.mode()
                latents = latents * self.vae.config.scaling_factor
            _, queries, keys = self.transformer(
                hidden_states=rearrange(latents, "(b t) c 1 h w -> b t c h w", b=B).to(torch.bfloat16),
                encoder_hidden_states=self.prompt.expand(B, -1, -1),
                timestep=torch.full((B,), TIMESTEP, device=images.device),
                return_dict=False,
                layer_hooks=[LAYER],
            )
        return [rearrange(x[LAYER][:, HEAD], "b (t h w) c -> b t c h w", t=T, h=H // 16) for x in (queries, keys)]
