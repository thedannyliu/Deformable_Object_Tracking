# A list of Potential/Performed Experiments

- this planning document is entirely human-written

## Performed

## Potential Experiments (Ideas)

1. feature concatenation experiments
   - concatenate bilinearly upsampled CogVideoX Q/K features and original all tracker low-res feature maps
   - problem: feature dimensions too large
   - pro: does not increase the number of tokens, may be some optimizations here based on how dot products are done on hardware
2. Completely replace allTracker's encoded low-res feature map features with CogVideoX Q/K - use these to calculate heatmaps.
    - replace f - feature vector for each query pixel/patch with upsampled Q
    - replace q - correlation vector with correlations calculated using CogVideoX's Q/K

2. seed the initial flow/motion estimates with best correlated patches from using Q and K
- next step up: train a small projection MLP to give initial estimates for 
3. Using the empty T5 text embedding
