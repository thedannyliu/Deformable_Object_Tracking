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

17. Cluster move (README "Moving to another cluster"): after step 1, check that the Hugging Face repo is **private** and holds all of `checkpoints/ditalltracker/` (5.1 GB). On SkyNet, check that `nvidia-smi` on a GPU node reports CUDA 12.x before building the cu124 envs. Check that one extracted Kubric archive gives `train/0000/0000_trajs_2d.npy` and `0000_visibility.npy` (the archive layout was checked from the first tar entry only).
18. VR-Folding rebuild: after `vr_fair_rebuild.sbatch`, `results/vr_fair100_rebuild/rebuild_status.json` should show 192 `matches_published` + 8 `unpublished_development` clips; any `hash_mismatch` means that clip is not the published one and is not queued

19. `run_ditalltracker.py` has only been run on plain AllTracker weights; on the first DiTallTracker checkpoint, check `run.json` says `lora_source: checkpoint` (not `none`), look at a few predicted tracks, and check the runtime/memory for the 147-frame clips (the whole clip goes through one forward pass)

20. The DiTallTracker VR-Folding rows use the published AllTracker inference settings (512 px, 4 iterations, visibility\*confidence >= 0.6), not the 384x512 DAVIS evaluation size; decide whether that is the comparison you want
