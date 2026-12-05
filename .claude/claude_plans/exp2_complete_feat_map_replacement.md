# Plan to Replace Low-Res Initial Feature Maps entirely

Completely replace allTracker's encoded low-res feature map features with CogVideoX Q/K - use these to calculate heatmaps.

- replace f - feature vector for each query pixel/patch with upsampled Q
- replace q - correlation vector with correlations calculated using CogVideoX's Q/K

---

*Everything below was written by Claude.*

## Summary

Experiment 2 is a new `--features dit_only` pathway in
[train_ditalltracker.py](../../models/DiTallTracker/ditalltracker/train_ditalltracker.py). The current model,
experiment 1, becomes `--features fused` and stays the default. In `dit_only`:

- AllTracker's ConvNeXt encoder (`cnn` + `dot_conv`) is deleted and never run.
- **q (cost):** the only cost volume is anchor Q · target K, using DiTracker's softmax cost (`DiTCorrBlock`). It has
  405 channels, exactly what the pretrained `convc1` already takes.
- **f (features):** the anchor frame's upsampled Q (64 channels) goes through a new 1×1 conv `q_proj` (64 → 256). The
  output is split into AllTracker's hidden-state and context features.
- Everything after that (update block, flow/visibility heads, convex upsampling, losses) is AllTracker's, starting
  from `alltracker.pth`.

The first run mirrors `train_quick.sh`: DiTracker's released LoRA, frozen; 2,000 steps; 24-frame clips. It is
compared on DAVIS (clean and corrupted) against `quick_control` and `quick_dit`.

## What AllTracker's feature map does today

AllTracker has one feature map per frame: `dot_conv(cnn(frame))`, 256 channels at stride 8
([alltracker.py:179-224](../../models/DiTallTracker/nets/alltracker.py#L179-L224)). It has three jobs. Experiment 2
gives each job a CogVideoX replacement:

| Role                         | AllTracker today                                                                                                                                                                 | Experiment 2                                            |
| ---------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------- |
| **q**: cost / correlation    | all 256 channels, anchor · target / √256, 5-level pyramid, 9×9 window → 405 channels ([alltracker.py:505-506](../../models/DiTallTracker/nets/alltracker.py#L505-L506), [blocks.py:81-130](../../models/DiTallTracker/nets/blocks.py#L81-L130)) | anchor **Q** · target **K** / √64, same pyramid and window, softmax per level → 405 channels |
| **f**: initial hidden state  | anchor channels 0–127 (`flowfeat`) ([alltracker.py:510-516](../../models/DiTallTracker/nets/alltracker.py#L510-L516))                                                                 | `q_proj(Q_anchor)` channels 0–127                        |
| **f**: context               | anchor channels 128–255 (`ctxfeat`) + time embedding ([alltracker.py:518-520](../../models/DiTallTracker/nets/alltracker.py#L518-L520))                                              | `q_proj(Q_anchor)` channels 128–255 + time embedding     |

The cost enters the update block only through `motion_encoder.convc1`, a 1×1 conv from 405 to 512 channels
([blocks.py:1097](../../models/DiTallTracker/nets/blocks.py#L1097)). Both `f` halves enter through `compressor`
([blocks.py:1283](../../models/DiTallTracker/nets/blocks.py#L1283)). Experiment 2 keeps both layers' shapes
unchanged, so every pretrained weight still loads.

## How the CogVideoX feature maps are calculated

This is the existing path in [dit_features.py](../../models/DiTallTracker/ditalltracker/dit_features.py) and
[net.py:50-61](../../models/DiTallTracker/ditalltracker/net.py#L50-L61), and experiment 2 reuses it unchanged. Shapes
are for one 24-frame Kubric clip at 384×512 (B = 1).

1. **Undo AllTracker's normalisation.** `Net.forward` maps frames to ImageNet-normalised values. `get_fmaps` maps them
   back to RGB in [0, 1], which is what DiTracker feeds the VAE and what its LoRA was trained on. The CogVideoX
   pipeline itself uses [-1, 1]. Frames are already padded to multiples of 64, so H and W divide by 16.
2. **Chunk the video.** The frames are processed in chunks of 12, and global frame 0 is prepended to each chunk:
   `[f0, f0..f11]` and `[f0, f12..f23]`, 13 frames each
   ([net.py:57-59](../../models/DiTallTracker/ditalltracker/net.py#L57-L59)). Thirteen is the latent length
   CogVideoX-2B was trained on (49 frames ÷ 4 temporal compression, + 1). Prepending frame 0 means the targets in every
   chunk are computed in the same attention context as the anchor.
3. **VAE-encode each frame on its own** (frozen, no grad, tiled)
   ([dit_features.py:62-63](../../models/DiTallTracker/ditalltracker/dit_features.py#L62-L63)). Each frame is encoded
   as a 1-frame video, so there is no temporal compression. [13, 3, 1, 384, 512] → latent mode [13, 16, 1, 48, 64],
   times the scaling factor 1.15258 → [1, 13, 16, 48, 64]. The latents are **not** noised.
4. **Build the token sequence** (`patch_embed`).
   - **Video tokens:** a Conv2d (16 → 1920, kernel 2, stride 2) patchifies each latent frame to 24 × 32 tokens. That
     gives 13 · 768 = 9,984 tokens, each 1920-d. CogVideoX-2B adds a fixed 3D sin-cos positional embedding, which the
     fork recomputes for a 13 × 24 × 32 grid. It has no RoPE (`use_rotary_positional_embeddings: false`).
   - **Text tokens:** the cached T5-XXL embedding of the empty prompt, [1, 226, 4096], is projected to 1920-d. It is
     computed once and stored next to the weights
     ([dit_features.py:18-30](../../models/DiTallTracker/ditalltracker/dit_features.py#L18-L30)).
   - **Total:** 226 + 9,984 = 10,210 tokens.
5. **Timestep conditioning.** t = 19 (of 1000) goes through a sinusoidal embedding and an MLP to a 512-d vector. That
   vector sets the shift, scale and gate of the AdaLN (`CogVideoXLayerNormZero`) in every block. It tells the model
   that the input is nearly clean.
6. **Blocks 0–16.** Each block runs full 3D self-attention over all 10,210 tokens (30 heads × 64), then an FFN. LoRA
   (r 128, α 64) adapts `to_q/to_k/to_v/to_out.0`
   ([dit_features.py:47-50](../../models/DiTallTracker/ditalltracker/dit_features.py#L47-L50)). Blocks 18–29 are
   never run ([cogvideox_transformer.py:565-567](../../models/DiTallTracker/ditalltracker/cogvideox_transformer.py#L565-L567)).
7. **Read Q and K in block 17.** After AdaLN, `to_q` and `to_k` (both with LoRA) give [1, 10210, 1920]. Each is
   reshaped to 30 heads × 64, and each head gets its own LayerNorm (`qk_norm`)
   ([cogvideox_transformer.py:72-85](../../models/DiTallTracker/ditalltracker/cogvideox_transformer.py#L72-L85),
   [L174](../../models/DiTallTracker/ditalltracker/cogvideox_transformer.py#L174)). The text tokens are dropped
   ([L109](../../models/DiTallTracker/ditalltracker/cogvideox_transformer.py#L109)) and only head 2 is kept: Q and K
   are each [1, 9984, 64] → [1, 13, 64, 24, 32]
   ([dit_features.py:71](../../models/DiTallTracker/ditalltracker/dit_features.py#L71)).
8. **Stitch the chunks.** The prepended frame 0 is dropped from each chunk and the chunks are concatenated:
   Q, K → [1, 24, 64, 24, 32]. The anchor's Q is therefore frame 0's second copy in chunk 0.
9. **Upsample to AllTracker's stride.** Bilinear ×2 gives [24, 64, 48, 64] each. They are concatenated as
   [24, 128, 48, 64] (Q then K) and returned from `get_fmaps`.

### From Q/K to q and f (new in experiment 2)

- **q, the cost.** Let Q₀ be the anchor's Q, [64, 48, 64], and K_t a target's K. For level l = 0..4, K_t is
  area-pooled by 2ˡ. The all-pairs volume is C_l(x, y) = Q₀(x) · K_tˡ(y) / √64, of shape
  [3072, 48/2ˡ, 64/2ˡ]. On each refinement iteration, a 9×9 window is bilinearly sampled around
  (coords1 + flow) / 2ˡ and soft-maxed over its 81 entries, giving 5 × 81 = **405 channels**. This is
  `DiTCorrBlock` in [net.py:21-26](../../models/DiTallTracker/ditalltracker/net.py#L21-L26), unchanged.
- **f, the features.** `q_proj(Q₀)` is a 1×1 conv, 64 → 256, giving [256, 48, 64]. It is split into `flowfeat`
  (0–127) and `ctxfeat` (128–255). Q₀ is a natural choice here, because it already describes "what this anchor pixel
  is looking for", which is exactly what the cost uses.

The DiT grid is stride 16, so in experiment 2 every stride-8 input is a bilinear interpolation of stride-16 features.
AllTracker's own stride-8 cost, which experiment 1 keeps, is gone. Any sub-16-pixel detail has to come from the
update block and the convex upsampler.

## Code changes

### 1. `net.py`: a shared base class and `DiTOnlyTracker`

- Move the parts both models share into `DiTBase(Net)`:
  - `__init__`, which creates `self.dit`.
  - `dit_fmaps(images_, B, T)`: the Q/K part of the current `get_fmaps`, returning [B·T, 128, H/8, W/8].
  - The `forward_sliding` override.
  - The `state_dict` filter that leaves out the frozen CogVideoX weights.
- `DiTAllTracker(DiTBase)` keeps `FusedConv` and its own `get_fmaps`/`forward_window`, so experiment 1 is unchanged.
- New class:

```python
class DiTOnlyTracker(DiTBase):
    """Experiment 2: no ConvNeXt encoder; Q.K is the only cost, and the anchor's Q gives the features."""
    NEW_PARAMS = ("lora_", "q_proj", "motion_encoder.convc1.")  # trained at the higher learning rate

    def __init__(self, model_dir, lora_path=None):
        super().__init__(model_dir, lora_path)
        del self.cnn, self.dot_conv  # never run; DDP would also fail on parameters that get no gradient
        self.q_proj = nn.Conv2d(HEAD_DIM, 2 * self.dim, 1)

    def get_fmaps(self, images_, B, T, sw, is_training):
        return self.dit_fmaps(images_, B, T)  # Q then K, 128 channels

    def forward_window(self, fmap1_single, fmaps2, *args, **kwargs):
        S = fmaps2.shape[1]
        q = fmap1_single[:, :HEAD_DIM]          # anchor Q
        k = fmaps2[:, :, HEAD_DIM:].flatten(0, 1)  # target K
        f = self.q_proj(q)                      # flowfeat | ctxfeat
        corr = DiTCorrBlock(q.repeat_interleave(S, dim=0), k, self.corr_levels, self.corr_radius)
        # Net.forward_window takes C from fmaps2 and otherwise uses only its shape, so pass f repeated
        return super().forward_window(f, f.unsqueeze(1).expand(-1, S, -1, -1, -1), *args, **kwargs, corr_fn=corr)

    def load_weights(self, state):
        """Loads alltracker.pth (ConvNeXt weights are skipped; q_proj keeps its init) or a full checkpoint."""
        state = {k: v for k, v in state.items() if not k.startswith(("cnn.", "dot_conv."))}
        missing, unexpected = self.load_state_dict(state, strict=False)
        missing = [k for k in missing if not k.startswith(("dit.", "q_proj."))]
        assert not missing and not unexpected, (missing, unexpected)
```

- The repeated `f` costs about 25 MB in bf16 for a 16-frame window. The alternative is editing `Net.forward_window`.
- Give `DiTAllTracker` the attribute `NEW_PARAMS = ("lora_", "convc1_dit")`, so the optimizer reads the list from the
  model instead of hard-coding it.

### 2. `train_ditalltracker.py`: the `dit_only` pathway

[CLAUDE.md](../CLAUDE.md) says to copy a training script for a new experiment. You asked for a pathway in the
existing script instead, and the change is small (two flags and about 10 lines), so that is what this plan does.

- **New flags:**
  - `--features {fused, dit_only}`, default `fused`.
  - `--init PATH`, default `checkpoints/alltracker.pth`. Experiment 2 passes the fitted `q_proj` start (step 3).
  - The script raises an error for `--features dit_only --dit none`.
- **`build_model`** ([L25-35](../../models/DiTallTracker/ditalltracker/train_ditalltracker.py#L25-L35)): load
  `args.init`, and choose `DiTOnlyTracker` or `DiTAllTracker` by `args.features`. Both call
  `model.load_weights(state)`.
- **`fetch_optimizer`** ([L38-49](../../models/DiTallTracker/ditalltracker/train_ditalltracker.py#L38-L49)): use
  `new = any(s in n for s in getattr(model, "NEW_PARAMS", ()))`. With `Net` this matches nothing, as now. In
  `dit_only`, `convc1` counts as new (1e-4): its input changes from AllTracker's raw cost to a softmaxed DiT cost. The
  rest of the head stays at 1e-5.
- Checkpointing and resuming need no change. The `state_dict` filter already drops the CogVideoX weights, and
  `cnn`/`dot_conv` no longer exist.

### 3. `fit_q_proj.py`: start `q_proj` from a least-squares fit (recommended)

A randomly initialised `q_proj` would give the pretrained update block hidden-state and context features it has never
seen, while most of the head trains at only 1e-5. Instead, fit `q_proj` to reproduce AllTracker's own anchor
features. `q_proj` is linear, so the fit is closed-form ridge regression, and it takes minutes:

- Build `DiTAllTracker` with `alltracker.pth` and the released LoRA. Its `get_fmaps` already returns
  [AllTracker 256 | Q 64 | K 64] per pixel, so X and Y come from the same forward pass and the same chunking.
- Run it on about 50 `kubric_au` clips (24 frames, 384×512): about 3.7 M pixels.
- Per pixel, X = [Q, 1] (65 values) and Y = AllTracker's 256 channels. Accumulate XᵀX and XᵀY in fp64, then solve
  W = (XᵀX + λI)⁻¹ XᵀY.
- Print R² separately for the `flowfeat` half and the `ctxfeat` half. This is a useful number in itself: how much of
  AllTracker's appearance feature a linear map can read off CogVideoX's Q.
- Save `alltracker.pth`'s weights without `cnn.`/`dot_conv.`, plus `q_proj.weight`/`bias`, to
  `checkpoints/ditalltracker/dit_only_init.pth`.

If R² is very low, the fit still gives the right per-channel mean and scale, which is most of what a cold head needs.

### 4. Evaluation and Slurm

- **[eval_ditalltracker.py](../../models/DiTallTracker/ditalltracker/eval_ditalltracker.py#L19-L31) `load_model`:**
  build `DiTOnlyTracker` when the checkpoint has `q_proj.` keys. Keep the `convc1_dit` → `DiTAllTracker` and `Net`
  branches as they are.
- **`training/training_scripts/train_quick_dit_only.sh`:** the same Slurm header as `train_quick.sh`, then:

```bash
python $CODE/fit_q_proj.py
python $CODE/train_ditalltracker.py --exp quick_dit_only --dit released --features dit_only \
    --init checkpoints/ditalltracker/dit_only_init.pth --max_steps 2000
python $CODE/eval_ditalltracker.py checkpoints/ditalltracker/quick_control checkpoints/ditalltracker/quick_dit \
    checkpoints/ditalltracker/quick_dit_only
```

- Add a line to `AGENT_USAGE.md` and the verification items below to `AGENT_VERIFY_LIST.md` once implemented.

## Decisions, with my recommendation

1. **Softmax or raw cost?** Use **softmax** (`DiTCorrBlock` as is).
   - It is what the released LoRA was trained for.
   - It keeps experiment 1 vs 2 a clean comparison: the only difference is whether the AllTracker features remain.
   - Raw Q·K/√64 is closer to what `convc1` was pretrained on, and makes a one-line ablation.
2. **Which features for f?** Use the **anchor's Q** (as you specified). Two cheap ablations, since both are already
   computed:
   - [Q₀, K₀]: 128 channels into `q_proj`.
   - All 30 heads of layer-17 Q: 1920 channels into `q_proj`. Requires keeping all heads in `DiTFeatures.forward`.
     Measured memory for 30-head concatenation was 38.7 GiB.
3. **Learning rates.** `q_proj` and `convc1` at 1e-4; the rest of the head at 1e-5. If the loss plateaus well above
   `quick_control`'s, raise the whole head to 1e-4 by adding `"update_block"` to `NEW_PARAMS`.
4. **LoRA.** Keep it frozen (`--dit released`) for the quick run. If experiment 2 works, the natural follow-up is to
   fine-tune the released LoRA rather than train one from scratch. `--dit lora` currently starts from scratch, so that
   needs a small change to `build_model`.

## Verification

- **Shapes at 384×512, T = 24:**
  - `dit_fmaps` → [24, 128, 48, 64].
  - `DiTCorrBlock(coords)` → [S, 405, 48, 64]; each level's 81 values sum to 1.
  - `q_proj(Q₀)` → [1, 256, 48, 64].
- **Experiment 1 is unchanged by the refactor:** `DiTAllTracker` gives the same flow before and after, on one clip
  with a fixed seed. Its `state_dict` keys are also identical.
- **No unused parameters:** a 2-step `dit_only` run under DDP (2 GPUs) succeeds. DDP raises an error if any trainable
  parameter gets no gradient.
- `fit_q_proj.py` prints R² for both halves. After loading `dit_only_init.pth`, `q_proj(Q₀)` matches the fitted
  prediction.
- Overfitting a handful of Kubric clips drives the loss down.
- **Optional, a cost-only baseline:** track each DAVIS query by the arg-max of the level-0 Q·K volume, with no head.
  This shows how much localisation the DiT cost carries at stride 8 before any training.
- Peak VRAM and step time from the logs. Expect a little less than experiment 1, since the ConvNeXt activations and
  the 256-channel cost volume are gone, but measure.

## Risks

- **Resolution:** with no stride-8 image cost, fine localisation may suffer. Expect δ at 1–2 px to drop first.
  Experiment 2 is mostly a test of robustness under corruption, where the DiT features should matter most.
- **Short run:** the pretrained head has to learn to read an entirely new cost and new features. Two thousand steps
  may not be enough, so a tie with `quick_control` is inconclusive, as in experiment 1.
- **Anchor context:** the anchor's Q comes from chunk 0, and targets in later chunks come from separate DiT passes
  (each with frame 0 prepended). This matches DiTracker and experiment 1, but in experiment 2 every match depends on it.
