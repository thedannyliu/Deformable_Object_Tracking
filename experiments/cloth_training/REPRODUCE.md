# Reproducing the cloth-tracking comparisons

## Offline check
Unzip accompanying-code.zip, enter its top-level directory, install NumPy and run `python reproduce_tables.py`. The offline command is also available below.

```bash
python reproduce_tables.py
```

This reads the included per-clip score files. It prints the domain, training-recipe, visibility-weight and threshold contrasts in AJ points for each appearance, with 2,000 paired garment bootstrap resamples stratified by category. One-pass contrasts appear when both contributing 192-clip evaluations are complete. The frozen evaluation manifest and training manifest identify the units.

## Rerunning predictions on PACE
The GPU training entry points use the existing Deformable-Tracking project layout. The top level contains the scripts directory and external/DiTracker. A sibling mu_zero_tracking_audit checkout supplies the prepared fixed evaluation queue, meshes, reference renderer, AllTracker source and upstream metric source. These GPU commands use those existing dependencies, the public checkpoints, and the project team storage tree. The ZIP includes local adapters and Slurm scripts. Large models, inputs and Python environments are provided separately on course storage.

From the Deformable-Tracking root, run the following for the new one-pass experiments in a clean result directory or to resume their recorded states.

```bash
sbatch scripts/vr_adaptation.sbatch wan_hard4 wan_five_radii
sbatch scripts/vr_adaptation.sbatch dit_fresh
sbatch scripts/vr_adaptation.sbatch dit_open
```

The first two WAN arms require `results/wan_vr_occlusion_trial/weighted/step_26096.pt`. The DiTracker arms use CogVideoX-2b and the open arm additionally requires both released tracking weights. The WAN backbone is Wan2.1-T2V-1.3B-Diffusers. The pinned DiTracker commit is 54fe2978e94300ad1c0f4ede7e4fad0f4d317327 and AllTracker is e7553135e7b361590dbccd10e2b274b024f41cd6. TAP-Vid scoring uses tapnet commit c2cbab81cc06092b5f05bfe2da7bfec54e2079c9. The original tracking project README packaged with the scripts documents preparation, warm-up, longer branches, native controls and evaluation. The source release for the mesh sequences is robotflow/vr-folding at 2d49d4ca4c9f7c6d8f97daedbeea99ccbb024878.

For visibility sensitivity, run `scripts/vr_visibility_hysteresis.py` with the archived probabilities available. For the full workbook run `scripts/export_comparison.py` with NumPy and openpyxl. Use Slurm allocations for training and model inference. Native internal inference resolution and refinement count vary by architecture.

## Reading the records
Rows contain one motion render per garment and appearance. The asset, not the clip or query, is the paired resampling unit. Higher AJ, visible-point accuracy and occlusion accuracy are better. The historic checkpoint brief reconstructs an early milestone from its archived files. The proposal similarly describes the experimental design retrospectively. The provided video uses an explicitly synthetic English rehearsal voice. Course-unit mapping follows the public syllabus. AI assistance was used for experiment code, analysis and writing.

The offline command also checks the independent moving-average reference and the 24-garment reserve against their saved summaries. It averages both appearances within garment. The reserve manifest was fixed before GPU inference. The primary comparison uses a static cutoff of 0.85. A subsequent secondary comparison uses the three-frame mean at the same cutoff.

The WAN four-cell comparison crosses the confidence training target (4 px or five radii) with the reporting rule (static 0.60 or temporal 0.60/0.95). `python check_confidence_interaction.py` prints the full ablation on both cohorts, paired intervals and prospective sample-size scenarios. The aggregate 24-garment cohort was frozen for a different primary contrast. The confidence analysis there is secondary.

The longer DiTracker comparison starts from the two 496-update checkpoints. Run each arm with its own allocation. Each checkpoints at least every 62 updates and resumes from its last saved optimizer state.

```bash
sbatch scripts/dit_vr_continuation.sbatch dit_open
sbatch scripts/dit_vr_continuation.sbatch dit_fresh
```

Both arms use the same shuffled clips, crop seeds and training schedule. Mean AJ on eight development renders selects among 496, 992, 1,984 and 3,968 total VR updates. The earliest checkpoint wins ties. The selected checkpoint uses the standard 0.60 cutoff for held-out evaluation. A separate inference-only experiment (`scripts/score_dit_vr_cutoff.py`) applies the same six-value development search to each initialization at step 496.


For the CogVideoX-2B + AllTracker extension, run `sbatch scripts/cog_alltracker.sbatch`. The official CogVideoX encoder and rank-128 LoRA initialization follow the fresh CoTracker3 arm. A local projection and RGB branch feed AllTracker’s dense update head. The two arms replay the same training clips, crop seeds and maximum number of labeled points. AllTracker uses frame-zero anchors, three refinements and 256 × 256 inference. CoTracker3 uses random visible query times in training, six refinements and 480 × 720 inference. Compare their scores as complete tracking recipes. The paper’s Table 6 AllTracker experiment used WAN-1.3B.

### Transferring training lessons to CogVideoX + AllTracker

The fixed-budget experiment crosses the four-pixel and five-radius confidence targets with initialization seeds 42 and 43. All four cells use 496 VR updates, batch one, the same shuffled clips, crop and query seeds, optimizer schedule and unit occlusion loss weight. The five-radius label is the fraction of thresholds (1, 2, 4, 8 and 16 pixels) passed by the detached position estimate on visible labeled points. Within each seed both losses start from the same saved tracking and LoRA parameters. Seed 42 uses the existing CogVideoX + AllTracker control. Submit the three additional cells with `sbatch scripts/cog_confidence.sbatch`.

The primary contrast is five-radius minus four-pixel mean AJ at cutoff 0.60, paired by garment and reported for each seed. Training draws stay fixed, so the second seed measures sensitivity to parameter initialization. For the secondary calibration analysis, select a cutoff separately for each trained checkpoint on the same eight development clips and then evaluate on 192 test renders. Development AJ also selects the checkpoint for the long runs at the fixed cutoff. Cutoff fitting reuses the selected weights and saved tracks.


The next matched continuation starts from each arm’s saved 3,968-step checkpoint, with AdamW moments retained. Run `sbatch scripts/dit_vr_continuation.sbatch ARM --sixteen-passes` for `dit_fresh`, `dit_open` or `cog_alltracker`. The three arms use the four-pixel confidence target for AllTracker and the released loss for CoTracker3. Each replays eight additional VR passes with a cosine learning rate restarting at 0.000025. Development mean AJ at the fixed 0.60 cutoff selects among 3,968, 5,952 and 7,936 updates. Results go to `results/dit_vr_sixteen_pass/ARM/result.json`.
