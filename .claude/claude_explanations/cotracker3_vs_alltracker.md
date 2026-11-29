I wrote this from memory of both papers and didn't re-fetch them. Check the exact strides, dimensions and layer counts against the code (`facebookresearch/co-tracker` and `aharley/alltracker`) before you build on them.

## Main differences

| | CoTracker3 | AllTracker |
|---|---|---|
| Output | Sparse set of queried points (grid or arbitrary), tracked jointly | Dense: a flow field from the query frame to every other frame, for every pixel |
| Formulation | Point tracks, with a transformer over (time × track) tokens | Multi-frame optical flow, similar in spirit to RAFT. Each iteration alternates 2D spatial convs with pixel-aligned temporal attention |
| Resolution | Features at about stride 4, but the number of tracks is limited by compute | Works on a high-res feature map and upsamples the flow to full resolution |
| Query | Any (t, x, y) | Effectively the first frame of a sliding window, with all of its pixels tracked forward and backward |
| Main contribution | Training recipe: pseudo-labelling real videos with multiple teacher trackers, plus a simplified architecture with online and offline variants | An efficient architecture for dense, high-res tracking in one model, trained on mixed data |

## How the feature vectors work

**CoTracker3**
- A CNN encodes every frame into a feature map, and an average-pooled pyramid gives several scales.
- Each track has its own **track feature vector**. It is initialised by bilinearly sampling the feature map at the query point in the query frame, then copied across all time steps.
- Each refinement iteration builds a **correlation feature** for every (track, time) pair. It samples a local patch of the frame-t feature map around the current position estimate, at each pyramid level. Then it takes the dot product with the track feature.
- Each transformer token combines the track feature, the correlation features, a Fourier encoding of the displacement, and a time embedding. The transformer alternates attention over time and attention across tracks.
- It outputs updates to position, visibility and the track feature, and this is repeated for M iterations.

**AllTracker**
- The feature vectors form the **dense feature map of the query frame**. This is a per-pixel version of CoTracker's per-track vector.
- Each iteration computes a RAFT-style local correlation. Every query-frame pixel's feature is compared with target-frame features in a window around its current flow estimate.
- Correlation features, the current flow and visibility/confidence, and a per-pixel hidden state or context feed the update block. The block's spatial convs mix information across neighbouring pixels, and its temporal attention mixes across frames at each pixel.

## Where point-wise features are used

- **CoTracker3:**
  1. Track-feature initialisation at the query point.
  2. Per-iteration correlation sampling at each track's current position.
  3. Token input to the transformer.
- **AllTracker:**
  1. The query-frame feature map.
  2. The correlation volume against each target frame.
  3. The context and hidden-state initialisation.

## Integrating world-model per-pixel features

The main difficulty is that world-model features are usually coarse (patch 14 or 16) and may be temporally compressed (tubelets). You will need a per-frame, high-res feature map. Use a guided upsampler such as FeatUp or LoftUp, or interpolate between frames. Beyond that, these are the options, roughly best first:

1. **Extra correlation channel (my top recommendation).** Compute a second correlation using the world-model features, with the same sampling around the current estimate. Concatenate it with the CNN correlation before the transformer or update block. It is semantic and appearance-invariant, so it should help most under deformation and occlusion. It also adds almost no new structure, and a zero-initialised projection leaves the pretrained behaviour intact.
   - CoTracker3: add the channels to the token input.
   - AllTracker: add them to the cost-volume input of the update block.
2. **Fuse into the encoder output.** Project the world-model features (1×1 conv or MLP), resample them to the stride-4 or stride-8 grid, and add or concatenate them to the CNN feature map with a zero-initialised residual. This changes the track-feature initialisation in CoTracker3 and the query-frame features in AllTracker. It is the simplest option, but it entangles the two feature types, so you will need fine-tuning.
3. **Context or hidden-state injection.** Use the world-model features as the context input for AllTracker, or add them to the track-token embedding in CoTracker3. This gives the model semantic priors for propagation without changing the matching.
4. **Better initialisation.** Run a coarse nearest-neighbour match in world-model feature space to get an initial flow or position, replacing zeros or "stay at the query position". This helps large motions and re-acquisition after occlusion.
5. **Auxiliary alignment loss.** Leave the architecture unchanged and distil the world-model features into the tracker's encoder. It has no inference cost, but it is the weakest way to use the features.

## Which tracker to start with

- **AllTracker** fits dense world-model feature maps naturally, because both are dense per-pixel grids. Its smaller, convolutional design is also cheaper to fine-tune.
- **CoTracker3** is easier if you only need features at sparse query points, since you just bilinearly sample the map.
- In both cases, freeze the world model, add zero-initialised adapters, and fine-tune the tracker with a low learning rate.

If you share which world model you're using (its patch size, whether it's per-frame or video-level, and its feature dimension), I can make the alignment and upsampling plan concrete. I can also look at how your repo currently wraps either tracker.