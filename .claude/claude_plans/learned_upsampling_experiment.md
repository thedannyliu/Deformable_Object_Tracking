CogVideoX Q/K features are H/16 × W/16: the VAE downsamples by 8 and the DiT patchifies by 2 ([feature_extractor.py:94-95](external/DiTracker/cotracker/models/core/cotracker/feature_extractor.py#L94-L95)). DiTracker then upsamples them bilinearly, without using the image ([ditracker.py:132-133](external/DiTracker/cotracker/models/core/cotracker/ditracker.py#L132-L133)).

**I'd start with option 1**, trained end-to-end with the tracking loss.

1. **Convex upsampling (RAFT-style):** a small conv looks at image features and predicts, for each H/8 pixel, softmax weights over its 3×3 coarse neighbours.
   - **Guidance is already computed:** AllTracker's ConvNeXt features are at H/8 ([alltracker.py:220-223](external/alltracker/nets/alltracker.py#L220-L223)), so you don't need a new image encoder.
   - **Safe for matching:** the output is a weighted average of real Q or K vectors, so Q·K stays meaningful. Use the same upsampler for both.
   - **Safe start:** add a zero-initialised correction to the log-bilinear weights, so training begins at roughly the current behaviour.

2. **Local cross-attention:** image features act as queries over a larger window of DiT features. [JAFAR](https://arxiv.org/abs/2506.11136v2) and [LoftUp](https://arxiv.org/html/2504.14032v1) are attention-based upsamplers of this kind. It is more flexible than 3×3 weights, but costs more.

3. **Pretrained upsampler:** [AnyUp](https://arxiv.org/html/2510.12764v2) is designed to work on any encoder's features without retraining, so it makes a good no-training baseline. I found no results for it on video-DiT Q/K features.

4. **Residual decoder:** upsample bilinearly, concatenate image features, and let convs predict a correction. This can add new detail, but it may also overwrite the DiT matching features with Kubric-specific appearance cues, weakening the robustness you want.

If you want to pretrain the upsampler separately, run the DiT on half-resolution frames and learn to predict the full-resolution features (H/32 → H/16 in original-image terms). JAFAR reports that training at low resolution [generalises to larger scales](https://arxiv.org/abs/2506.11136v2).

**What to expect:** options 1 and 2 mostly sharpen object boundaries. They can't recover detail the DiT never encoded within a 16-pixel patch, and AllTracker's own H/8 cost already helps with fine localisation. I'd therefore compare bilinear, AnyUp and option 1 before building anything heavier.
