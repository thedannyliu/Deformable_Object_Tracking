# Deformable-Tracking

The course report tests how training data, tracking initialization and visibility decisions affect RGB tracking on folding cloth. The research methods inventory links each applied skill to a result or an audit. [Report](course_project/report.pdf) · [Skills and evidence](course_project/SKILLS.md) · [Review-driven experiments](course_project/reviewer_evidence/SELF_REVIEW.md) · [Accompanying code](course_project/accompanying-code.zip)

Ready: **500 CoTracker3 Kubric sequences (0000-0499)**, 60,000 original RGB frames, 120 frames per sequence at 512 x 512. This is a deterministic subset, without an artificial train/validation split.

Shared project: `/storage/ice-shared/cs8803dml/Deformable-Tracking`
Native dataset root (pass this to `KubricMovifDataset`): `/storage/ice-shared/cs8803dml/Deformable-Tracking/data/CoTracker3_Kubric/train`
Personal code/environment workspace: `/storage/ice1/2/9/eliu354/Projects/Deformable-Tracking`
The scratch workspace's `data` symlink points to the shared `data` directory.

Source: https://huggingface.co/datasets/facebook/CoTracker3_Kubric
Pinned dataset revision: `a23b6e6e332595c9d92944680a10415e93bfd1e1`
Upstream dataset license: Apache-2.0 (see metadata/upstream_README.txt).
Extracted data: 218.56 GiB (234,681,894,161 bytes). Downloaded archives were verified and removed after extraction; no duplicate archive set is retained.

Each `train/<id>/` contains the original `<id>.npy`, `frames/`, and all other source files including depth/segmentation-related data. No annotations were discarded, converted or resized. The dictionary annotation retains camera, coords, coords_depth, depth, metadata, segmentations and visibility.

Raw `coords` axes are [points, frames, xy]. Raw `visibility=True` means OCCLUDED. The official parser applies logical_not and transposes to [frames, points]; account for this when writing a custom loader.

All 500 archive SHA256 values match the pinned Hugging Face LFS hashes. Every RGB image was fully decoded, annotation shapes/finite visible coordinates were checked, and every extracted file was hashed. Official CoTracker CPU loader checks passed for 0000, 0249, 0488 and 0499; the final check read full 120-frame samples and counted all 500 sequences. Source sequence 0488 contains two infinite coordinate values for one occluded point in frame 117. Its original bytes are preserved; the official parser filters such trajectories before sampling. See metadata/source_quality_0488.json. No visible coordinates are nonfinite. See metadata/final_audit.json, metadata/sequences/, metadata/summary_500.json and manifests/sequences_500.txt / .jsonl for receipts and ordered sequence lists.

The unmodified official parser source is pinned to commit `82e02e8029753ad4ef13cf06be7f4fc5facdda4d` in `external/co-tracker` under the scratch workspace. The minimal preparation `.venv` contains NumPy/Pillow, not the full training stack. The November 21 preparation job validated the loader using an existing tracking environment. The subsequent GPU experiments are described below.

Keep code, Git repositories, Python environments, credentials and Slurm logs in personal scratch. This course directory is class-readable; project files are owner-writable. Run preparation, loading, training and simulation through Slurm, not on login nodes.

Preparation scripts and CPU Slurm templates are in the scratch workspace's `scripts/`; metadata records the job IDs. To inspect provenance, read `metadata/dataset_config.json`. Existing validated sequences are reused by `scripts/prepare_kubric.py --limit 500 --workers 4` when run with the preparation environment in a CPU Slurm job.

## DiTracker experiments on PACE

The GPU entry points use the existing `../WM/.venv-wan/bin/python` environment, the DiTracker checkout at `external/DiTracker` (commit `54fe2978e94300ad1c0f4ede7e4fad0f4d317327`), and the sibling `mu_zero_tracking_audit` project's frozen VR dataset, TAP-Vid scorer and AllTracker implementation. The AllTracker source commit is `e7553135e7b361590dbccd10e2b274b024f41cd6`. The canonical shared root is `/storage/ice-shared/cs8803dml/Deformable-Tracking`.

### Open-checkpoint VR-Folding evaluation

From the project root, submit `sbatch scripts/vr_ditracker.sbatch`. Workers acquire per-clip locks and reuse completed predictions. After all 192 held-out renders finish, run `.venv/bin/python scripts/summarize_vr_ditracker.py`. The shared `results/vr_ditracker_open` directory contains per-render predictions and scores, `paired_scores.csv`, and `comparison.json`.

This uses the released CogVideoX-2B DiTracker head and LoRA with the upstream predictor. The backbone revision is `1137dacfc2c9c012bed6a0793f4ecf2ca8e7ba01`. Every clip uses its frozen RGB, query and target hashes, a 480 × 720 internal resolution, six refinement iterations, the 5 × 5 support grid, BF16 autocast and visibility × confidence > 0.6. The model sees the full clip. The protocol evaluates 2D projections from 96 held-out garment assets under uniform and textured appearances. Absolute scores use the original benchmark scorer and video weighting. Uncertainty on the DiTracker–AllTracker difference uses paired asset resampling within garment category.

The November 28 run completed all 192 renders. Each column below is a percentage. Across the 96 assets, the paired 95% bootstrap interval for the DiTracker minus AllTracker AJ difference was +0.41 to +2.28 points on uniform cloth and −2.23 to −0.10 on textured cloth.

| Model | Uniform AJ | Uniform δ avg | Uniform OA | Textured AJ | Textured δ avg | Textured OA |
|---|---:|---:|---:|---:|---:|---:|
| DiTracker (open, offline) | 49.00 | 64.31 | 74.49 | 51.32 | 66.95 | 75.44 |
| AllTracker | 47.66 | 62.11 | 72.35 | 52.46 | 67.92 | 74.92 |
| BootsTAPIR | 50.99 | 64.78 | 76.78 | 56.64 | 68.95 | 78.90 |
| CoTracker3 online | 44.96 | 63.21 | 73.95 | 50.37 | 66.64 | 76.99 |
| TAPNext++ | 41.27 | 60.33 | 72.19 | 42.65 | 63.65 | 73.93 |
| Track-On-R | 46.88 | 64.92 | 71.13 | 50.49 | 68.15 | 75.24 |
| TAPTRv3 R18 | 43.05 | 63.36 | 77.27 | 43.28 | 67.30 | 74.92 |

### Kubric training with WAN-1.3B and an AllTracker head

From the project root, launch each method once on a GPU allocation.

```sh
sbatch scripts/wan_alltracker.sbatch --mode frozen --epoch --frames 16 --steps 496
sbatch scripts/wan_alltracker.sbatch --mode lora --epoch --frames 16 --steps 496
```

The epoch experiment reserves sequences 0496–0499 for validation and visits each of 0000–0495 once in a shared seeded permutation. Each update uses one 16-frame, 256 × 256 Kubric crop and first-frame visible queries. The native AllTracker head receives matching costs from WAN layer 15 query/key features and a trainable higher-resolution convolutional branch. The head starts from random weights in both runs. The frozen configuration trains the projection, convolutional branch and head. The LoRA configuration also trains rank-8 adapters on that layer's self-attention query/key projections. Both use AdamW at 0.0002 and three refinement iterations. The paper-scale configuration uses batch four and 128,000 updates. The local experiment uses batch one and sparse Kubric point supervision.

The pretrained WAN encoder and VAE are pinned to `Wan-AI/Wan2.1-T2V-1.3B-Diffusers@0fad780a534b6463e45facd96134c9f345acfa5b`. A deterministic empty prompt embedding from its UMT5 encoder is stored in the same checkpoint folder. To regenerate it, run `scripts/wan_empty_prompt.py` with the project GPU Python, a node-local cache directory and an output path.

Shared `results/wan_alltracker_epoch_16f/{frozen,lora}/latest.pt` holds the trainable weights, optimizer and completed step. The model reconstructs frozen parameters from the pinned backbone. Resubmitting the same command continues from the checkpoint. After both methods finish, run `../WM/.venv-wan/bin/python scripts/summarize_wan_alltracker.py` on a Slurm GPU to reload both checkpoints and recompute held-out EPE and PCK@4. The separate `results/wan_alltracker_pilot` directory holds the earlier four-frame, 64-update trials.

On the four fixed validation sequences, the saved checkpoints gave these video-mean results after reloading on a Quadro RTX 6000. EPE is measured in pixels; PCK@4 counts visible post-query points with endpoint error below four pixels.

| Method | EPE (px) | PCK@4 (%) |
|---|---:|---:|
| Stationary | 18.25 | 31.75 |
| Before training (both) | 19.41 | 28.03 |
| Frozen WAN | 17.42 | 32.07 |
| WAN with LoRA | 16.08 | 32.30 |

Both modes completed 496 updates on 496 distinct training sequences. LoRA resumed with its optimizer state at step 124 on a Blackwell GPU. The largest per-sequence difference between final training-time validation and checkpoint replay was 0.004 pixels EPE and 0.03 percentage points PCK@4. Full per-sequence values, devices and checkpoint hashes are in shared `results/wan_alltracker_epoch_16f/comparison.json`.

### VR-Folding evaluation of the locally trained checkpoints

Submit `sbatch --array=0-1 scripts/vr_wan_alltracker.sbatch` to evaluate the two saved step-496 checkpoints. Each worker first checks that sliding-window inference reproduces direct inference for the first 16 frames on a development clip. Workers then run inference on the 192 held-out renders and save each prediction under shared `results/vr_wan_alltracker_epoch_16f/{frozen,lora}/`. Run `.venv/bin/python scripts/summarize_vr_wan_alltracker.py` to verify the inputs and predictions, replay the TAP-Vid scorer, and generate `paired_scores.csv` and `comparison.json` in that results directory.

Each checkpoint takes the original 256 × 256 RGB and 16 frame-zero queries. The AllTracker head uses 16-frame windows with an eight-frame stride and three refinement updates. The WAN query features from frame zero of the first window remain fixed throughout the clip. For later windows, the WAN encoder receives frame zero, seven preceding frames and eight new frames to generate keys for those eight frames. Bilinear sampling at each exact query gives the predicted displacement, visibility and confidence. The visibility decision uses visibility × confidence ≥ 0.6. The scorer excludes the query frame, weights clips equally within appearance, and pairs models on the same 96 garment assets.

The December 2 evaluation scored all 384 local predictions. AJ measures joint position and visibility, δ avg measures position accuracy on ground-truth visible points averaged over five pixel thresholds, and OA measures occlusion accuracy. All scores below are percentages. The stationary control keeps each query at its original position and predicts it is always visible.

| Model | Uniform AJ | Uniform δ avg | Uniform OA | Textured AJ | Textured δ avg | Textured OA |
|---|---:|---:|---:|---:|---:|---:|
| Frozen WAN + AllTracker head | 24.33 | 51.07 | 55.86 | 24.29 | 50.57 | 55.60 |
| WAN LoRA + AllTracker head | 24.32 | 50.68 | 55.32 | 25.47 | 51.59 | 56.17 |
| Stationary, always visible | 23.84 | 51.96 | 55.72 | 23.84 | 51.96 | 55.72 |
| Released AllTracker | 47.66 | 62.11 | 72.35 | 52.46 | 67.92 | 74.92 |
| Released DiTracker | 49.00 | 64.31 | 74.49 | 51.32 | 66.95 | 75.44 |

On textured cloth, LoRA improved AJ over frozen WAN by 1.18 percentage points (paired 95% bootstrap interval +0.87 to +1.47). The uniform-cloth difference was −0.01 points (−0.29 to +0.25). Both checkpoints scored below the stationary control on δ avg in both conditions. The LoRA model marked 92.04% of labeled post-query samples visible on uniform cloth and 87.74% on textured cloth, compared with 55.72% in the reference for both. The largest raw frame-zero deviations were 2.33 pixels for frozen WAN and 2.77 for LoRA. The released systems used their own inference settings, including 512 × 512 for AllTracker and 480 × 720 for DiTracker.

### Matched Kubric and VR-Folding continuations

Both branches restore the trainable parameters and AdamW state from the same LoRA checkpoint at step 496. The first comparison adds 496 updates at batch one. It uses a 16-frame crop, 256 × 256 resolution, at most 16 initially visible point queries per clip, three update iterations, learning rate 0.0002 and the previous loss for both domains. The original Kubric run requested up to 256 point tracks. The lower common cap matches the number available in each VR render. Each continuation visits its 496 training clips once during this stage. Additional stage-two updates use effective batch four through four equally weighted clips per optimizer update and stop at cumulative step 25,600. There are 24,608 batch-four updates after the first paired comparison. This schedule matches 20% of the paper's update count and uses a smaller batch early on.

The Kubric branch uses sequences 0000–0495. The VR branch selects 62 training assets per category and uses two appearances per asset. Both appearances share the same motion and labels. Each VR motion has 32 exports sampled across the fold. Training selects a contiguous 16-export window, samples points visible at its start and excludes trajectories with unknown visibility in that window. Training and test have distinct garment IDs, including across appearances. The VR manifest also checks canonical mesh hashes against the 100 benchmark assets. The upstream per-category split uses sorted instance IDs, a NumPy RandomState permutation with seed 0, proportions 8:1:1, and the remainder assigned to training. This project additionally excludes every official validation/test ID across categories and all 100 assets in its own development and test cohort. The data loader applies the published split at the asset level; training uses 2D mesh-derived annotations, without the official 3D grip-interval task.

#### Correspondence with the DiTracker paper

The authors explicitly replace AllTracker's ConvNeXt feature backbone with WAN-1.3B and retain an AllTracker tracking head. The matched comparison uses that high-level design. Our code deletes the original ConvNeXt and its output projection, uses independently VAE-encoded frames and self-attention queries and keys from WAN layer 15, and passes matching features to the native AllTracker correlation pyramid and recurrent flow/visibility/confidence heads. The WAN generator uses input RGB frames and a deterministic empty prompt. No generated future images or final generated video latents are supplied to the tracking head. [DiTracker §5.5 and Appendix §7.4](https://arxiv.org/html/2512.20606v2#S5.SS5)

The local adapter projects the WAN Q/K and concatenates them with a trainable three-layer RGB convolutional branch. The single dot product in AllTracker then sums the branches' matching costs. The main CogVideoX + CoTracker3 implementation in the paper instead computes separate softmax matching costs, concatenates them and learns a cost projection. Our LoRA is rank 8 on the Q/K projections of WAN layer 15. Our coordinate loss uses visible points only and our confidence target is a four-pixel error. The paper's main CoTracker3 recipe gives occluded coordinates one-fifth weight under a six-pixel Huber loss and uses a 12-pixel confidence target. The paper separately reports batch four, Kubric and 128,000 steps for its WAN + AllTracker variant. The pinned release examined here supplies the CogVideoX tracker and its training code. Exact WAN + AllTracker fusion, auxiliary supervision and LoRA choices for the authors' table 6 run could not be verified from that release. [DiTracker Appendix §§8–9](https://arxiv.org/html/2512.20606v2#A8) · [Official release](https://github.com/cvlab-kaist/DiTracker/tree/54fe2978e94300ad1c0f4ede7e4fad0f4d317327) · [GarmentTracking split implementation](https://github.com/xiaoxiaoxh/GarmentTracking/blob/83d3a085e5e6b30f81ab05ea75e37798d3221d5d/datasets/tracking_dataset.py#L918) · [GarmentTracking split configuration](https://github.com/xiaoxiaoxh/GarmentTracking/blob/83d3a085e5e6b30f81ab05ea75e37798d3221d5d/config/train_tracking_default.yaml)

The original 96 held-out assets, 192 RGB hashes, appearance pairs, exact query IDs, 0.6 visibility threshold, per-video TAP-Vid scorer and category-stratified paired bootstrap remain fixed for both checkpoints. Shared results for each milestone live in `results/wan_domain_comparison/score_992` and `score_25600`. Each completed comparison writes a CSV with per-render scores and a JSON with paired differences and 95% intervals. Intervals quantify variation across test assets for these particular training runs.

The prepared VR training subset contains 496 verified renders from 248 distinct garments, with 124 clips per category. The earlier 96-asset benchmark includes 73 official training instances, 10 validation instances, and 13 test instances. All are excluded from both training data selection and any use of their appearances or labels for optimization. Input hashes and the official split reconstruction are under shared `data/VR_Folding_train/manifest`. The preparation directory used 5.2 GiB including mesh data, reserves and working files. The complete pinned folding archive totals 128.35 GiB compressed and 145.52 GiB of member contents before filesystem overhead (10,282,476 members). About 423 GiB of course space remained after subset preparation on December 2.

#### First comparison after 496 additional updates

| Training data | Uniform AJ | Uniform δ avg | Uniform OA | Textured AJ | Textured δ avg | Textured OA |
|---|---:|---:|---:|---:|---:|---:|
| Common starting checkpoint | 24.32 | 50.68 | 55.32 | 25.47 | 51.59 | 56.17 |
| Kubric continuation | 26.92 | 52.35 | 59.54 | 27.28 | 52.36 | 59.58 |
| VR-Folding continuation | 32.28 | 54.83 | 62.28 | 31.71 | 54.78 | 61.83 |

The VR-Folding continuation exceeded the Kubric continuation by 5.36 AJ points on uniform cloth (95% paired interval +4.56 to +6.09) and 4.43 on textured cloth (+3.67 to +5.13). Both location and occlusion accuracy improved. The experimental unit is the garment. Each branch used a single training seed. The supervision cap was 16 points, with a mean of 16.00 usable points per Kubric training clip and 12.31 per VR training clip. The inference protocol and query count were identical for all 192 evaluation clips.

#### Separate matching costs on the VR-Folding continuation

The third branch inherits the step-496 LoRA weights and the AdamW state. The WAN and RGB streams each compute an AllTracker correlation pyramid. Each level normalizes its 9 × 9 target offsets with a separate softmax per stream. A learned linear map combines the two 81-entry vectors into the 81 channels expected by the native motion encoder. Its initial weights average the two distributions. The released DiTracker + CoTracker3 implementation provided the reference for separate normalization and learned fusion. This trial uses a dense AllTracker head with a single reference pixel per correlation lookup. The exact WAN + AllTracker adapter used by the authors remains undocumented in the pinned release.

Submit `sbatch scripts/vr_fusion_trial.sbatch` to evaluate the initialized adapter, train from step 497 through 992 on VR-Folding, and evaluate it again. The trainer waits for a verified baseline, replays the original VR continuation's clip order and crop seeds, and checks the supervised point counts at every step. Both evaluations use the same 96 held-out garments, 192 renders and frame-zero queries as the two domain controls. The course directory `results/vr_wan_separate_cost_496` holds the checkpoint files, training time in `training.json`, and the reports `before_summary.md` and `after_summary.md`. The final report includes both the within-branch training gain and the difference from the original VR branch at the same update count.

The trial completed 496 updates on one L40S in 4 min 49 s from the first update to the last. All 496 training clips were distinct. Both checkpoints were scored on all 192 evaluation renders.

| Separate-cost VR branch | Uniform AJ | Uniform δ avg | Uniform OA | Textured AJ | Textured δ avg | Textured OA |
|---|---:|---:|---:|---:|---:|---:|
| Before VR training, step 496 | 23.63 | 50.61 | 55.13 | 24.76 | 51.54 | 55.50 |
| After VR training, step 992 | 26.46 | 52.29 | 60.78 | 25.81 | 52.18 | 60.55 |

Within this single run, AJ improved by 2.83 points on uniform garments (paired 95% interval +1.94 to +3.70) and 1.05 points on textured garments (+0.03 to +2.02). The original VR branch finished 5.82 points ahead on uniform garments and 5.89 ahead on textured garments. Accounting for the initial difference between adapters, the original branch gained 5.13 and 5.19 more AJ points during the same 496 updates.


### Matched native AllTracker control and final-report diagnostics

The native control keeps the upstream AllTracker ConvNeXt backbone with torchvision's ImageNet ConvNeXt-Tiny initialization (weight SHA-256 prefix `983f1562`). It trains the native tracking head from random initialization and updates the full network. The WAN comparison uses the pretrained video backbone with LoRA. The two training recipes have 16,476,962 and 4,002,306 trainable parameters, respectively.

`scripts/native_matched.sbatch` runs the same 496 Kubric warm-up draws, then VR-Folding using the original sample seeds, 256 × 256 inputs, 16 frames, three refinements, AdamW and learning rate 0.0002. It checks the Kubric sequence IDs and every VR clip ID and supervision count against the original logs. The first 496 VR updates use batch one and subsequent updates use effective batch four. Predictions, per-clip scores and paired confidence intervals at cumulative steps 496, 992 and 25,600 are written under shared `results/native_alltracker_matched/score_<step>/`. Each milestone's report compares native and WAN using the same inputs, query points, inference settings and scoring masks.

`scripts/final_report_diagnostics.py` replays the frozen step-25,600 WAN VR and released DiTracker predictions on all 96 garments and scores all four combinations of coordinate and visibility outputs. The mixed outputs are diagnostic hybrids. It also compares paired appearances and counts visibility errors, excluding frame zero and unknown visibility labels. The false-visible rate averages, across garments within an appearance, each clip's fraction of labeled occluded samples predicted visible. Reappearance refers to the first three consecutive labeled visible samples after a labeled occlusion. Report figures and per-clip counts are under shared `results/wan_domain_comparison/score_25600/final_report/`.

`scripts/report_threshold_calibration.py` selects a shared decision threshold on the four separate development garments, then evaluates it on the 96 garments previously used for diagnosis. It keeps the step-25,600 model, coordinates and raw scores fixed. On the eight development renders the selected threshold was 0.85. In the evaluation cohort it increased AJ by 0.23 points on uniform cloth and by 0.22 on textured cloth. This exploratory analysis is reported separately from the main comparison at the original 0.60 threshold.

The released AllTracker checkpoint was also scored at the project's 256 × 256 input size and three refinement iterations using `scripts/report_released_alltracker.py`. It reached 45.08 uniform AJ and 49.32 textured AJ, compared with 47.66 and 52.46 at 512 × 512 and four iterations. Results and garment-paired intervals are in `final_report/released_alltracker_matched/summary.md` under the WAN step-25,600 evaluation.

After 496 Kubric updates, the newly trained native AllTracker reached 19.19 uniform AJ and 19.30 textured AJ. At step 992, after 496 additional VR updates, it reached 9.07 and 8.88. At that checkpoint it classified 5.09% and 4.98% of visibility-labeled samples after the query frame as visible, averaging rates across clips. See `results/native_alltracker_matched/score_992/visibility_by_step.json` for the conditional rates.


### VR-Folding ablations on the 96 held-out garments

Every garment contributes a uniform and a textured render with identical query points across model variants. The contrasts below report percentage-point changes in average Jaccard. Paired 95% intervals in the per-experiment reports resample garments within category and condition on a single training seed.

| Intervention | Comparison | Uniform Δ AJ | Textured Δ AJ |
|---|---|---:|---:|
| Suppress WAN target matching features | Step 25,600, full matching on the same GPU | −13.08 | −13.38 |
| Suppress RGB target matching features | Same | −0.12 | −0.15 |
| Suppress both target matching streams | Same | −13.75 | −13.99 |
| Freeze the warm-up Q/K LoRA weights during 496 VR updates | Update Q/K LoRA with identical draws, steps 497–992 | +0.59 | +0.37 |
| Average the last three visibility scores, including the current frame | Framewise score, coordinates fixed | +0.29 | +0.20 |
| Correct false-visible predictions using ground truth | Unchanged coordinates and all other visibility decisions | +12.25 | +12.56 |
| Double the weight of occluded labels for 496 additional VR updates | Unit weight, shared step-25,600 parent and matched draws | +0.30 | +0.45 |

The matching ablation changes the target side of the correlation only. The reference features still initialize the recurrent tracker and supply context. In the separate early training ablation, both models start with the same trained LoRA weights and train the head. Each sees exactly the same 496 clips, crops and supervised queries on the same L40S. The resulting AJ scores for updating LoRA are 32.38 and 32.48, and for freezing it are 32.97 and 32.85.

Doubling the occlusion loss weight lowered false-visible rates by 4.98 and 5.35 points but increased missed-visible rates by 2.87 and 2.48 points. Occlusion AUROC improved by 2.02 and 2.21 points. Oracle interventions use ground truth and quantify the error budget. The deployed models use their own visibility predictions.

The native VR continuation reached 37.59 and 37.52 AJ at step 5,952. The WAN VR continuation reached 37.24 and 36.59 at the same step. This milestone should be distinguished from the early step-992 architecture comparison and from the long-run endpoint.

Shared `results/wan_vr_ablations/` contains the per-garment scores and three report figures, `model_ablation.png`, `visibility_ablation.png`, and `occlusion_weight_effect.png`. Its `domain_interaction_992/` directory contains the paired four-cell comparison. The matched occlusion training scores are under `results/wan_vr_occlusion_trial/score_26096/`.
