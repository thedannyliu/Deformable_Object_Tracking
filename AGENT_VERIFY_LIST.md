# Agent Verify List

A running list of items that need to be verified after code is added by agents. Automatically added to by agents, remove items that are unnecessary.

## TODO List:

1. verify input and output shapes to new DiTracker alltracker integration

2. visualize point tracking outputs of initial integration

3. verify the README "DiTracker -> AllTracker Integration" clone steps on a fresh clone (both checkouts succeed and `external/DiTracker/checkpoint/` contains the weights)

4. after `build_env.sbatch`, check the log ends with SETUP_DONE (both `nets.alltracker` and DiTracker's `VDMEncoder` import in the `ditalltracker` env)

5. after `download.sbatch`, check `data/alltracker/kubric_au`, `data/alltracker/ce64/kublong` and `data/tapvid_davis/tapvid_davis.pkl` exist (the archive layouts were not checked before writing the script)

6. in the P1 smoke test, check CogVideoX-2B Q/K at 384×512 have shape [1, T, 64, 24, 32] and look reasonable (the paper used 480×720)

7. look at point tracks from a trained DiTallTracker checkpoint on a few DAVIS videos (only the scores have been checked so far)

8. corrupted DAVIS uses 4 of ImageNet-C's 15 corruptions, applied at 384×512, so its scores are not comparable with the DiTracker paper

9. in the first `train_lora_8h.sh` log, check the `benchmark:` line: the chosen step count is sensible, peak memory is well under 48 GB, and the last step finishes before the 8 h limit. Its 2-GPU startup timing (shared between both GPUs) has not been run, since only 1 GPU was available for testing

10. CogVideoX distillation: after the first `cache_kubric.sh` shard, open a few cache files and check that the frames, Q/K and Kubric tracks line up (e.g. frame 0's Q at a track's start matches K near the track in later frames)

11. CogVideoX distillation: `cache_real.sh` reads `data/real_videos`, whose source has not been chosen (DAVIS-2017 train, YouTube-VOS or the deformable-object training split); it must not contain the 30 TAP-Vid-DAVIS evaluation videos

12. CogVideoX distillation: the student-only augmentations in `cogvideox_distill/data.py` are meant to differ from the 4 DAVIS-C corruptions; look at a few augmented clips to check their severities are sensible

13. `lora_8h` (job 7573561) ran with the two GPUs on different LR schedules (rank 0: 5925 steps, rank 1: 5965), a bug in `train_timed.py` since fixed. The difference is small, but if `lora_8h` results matter, rerun it; in the next timed run's log, check both `benchmark:` lines give the same step count

14. CoTracker3 Kubric: `datasets/cotracker_kubric_dataset.py` treats `<name>_visibility.npy` as OCCLUSION (True for every out-of-frame point; CoTracker's loader negates it too). Checked by drawing one clip; look at a few more training clips with tracks drawn

15. LR search (`training/hyperparameter_tuning/lr_search*.sh`): trials last 1.75 h (a fifth of a full run) on 50% of the data, with each schedule compressed into the trial, so the winner is a short-run proxy. Check `checkpoints/ditalltracker/lr_search/<tag>/results.json`: the best trial should beat the "init (no fine-tuning)" row (plain released AllTracker, when starting from `alltracker.pth`), and the top trials should not be within noise of each other on 50 validation clips

16. `train_kubric_frac.sh` (8 array tasks x 2 L40S x 8 h): in the first log, check the `benchmark:` line and the `lr ... videos ...` line (LR and schedule from the search, video count = pct x 5)

17. Cluster move (README "Moving to another cluster"): after step 1, check that the Hugging Face repo `ditalltracker-checkpoints` says **Private** and holds all 15 `.pth` files under `checkpoints/ditalltracker/` plus `checkpoints/cogvideox-2b/empty_prompt_embedding.pt` (5.4 GB), and that the dataset repo `vr-fair-20261028-prepared` says **Private** and holds 200 clip folders (1,000 files, 2.1 GB). On SkyNet, the first VR-Folding worker re-checks each clip's RGB/GT SHA256 against the queue, which confirms the download. Commit the VR-Folding results only after the jobs writing to `results/vr_fair100_rebuild/` and `models/DiTallTracker/logs/` finish (the first commit, on 2026-12-17, is a snapshot taken mid-run). The `.gitignore` now commits results and `data/vr_fair_20261028/{team_runs,quality}`: check that `git status` after a new run shows only files you want in Git (large prepared clips under `results/*/data/` stay ignored). On SkyNet, check that `restore_untracked.sh` prints no `missing`/`WARNING` lines, and that `nvidia-smi` on a GPU node reports CUDA 12.x before building the cu124 envs. Check that one extracted Kubric archive gives `train/0000/0000_trajs_2d.npy` and `0000_visibility.npy` (the archive layout was checked from the first tar entry only).
18. VR-Folding rebuild: after `vr_fair_rebuild.sbatch` (re-rendering instead of copying `data/vr_fair_20261028`), `results/vr_fair100_rebuild/rebuild_status.json` should show 192 `matches_published` + 8 `unpublished_development` clips; `hash_mismatch` (GT/queries differ from the published package) or `input_mismatch` (RGB/GT/queries differ from `docs/experiments/2026-12-17-vr-fair100-ditalltracker/input_hashes.csv`) means that clip is not queued

19. `run_ditalltracker.py` on DiTallTracker: checked on 4 clips at 256 px with `quick_dit` (`lora_source: checkpoint`, 11.5 GiB peak, 88 s on the 147-frame clip, RTX 6000). Still look at a few predicted tracks drawn on the frames, at both settings

20. VR-Folding settings: both run 4 iterations (DiTallTracker's training count) and differ only in resolution (`EVAL_SETTINGS` in `tracking_benchmark/core/extra_models.py`). Danny's WAN/AllTracker runs use 3 iterations at 256 px, so the `_256` rows still differ from them in iteration count; decide whether a 3-iteration run is also wanted

21. VR-Folding 512 px on SkyNet: `eval_vr_folding_512.sbatch` asks for `--constraint=a40` (CogVideoX attention at 512 px ran out of memory on a 24 GB RTX 6000). Check the first job's log for memory errors and that the `--partition/--account/--qos` lines (`hays-lab`, `short`) are right for you
