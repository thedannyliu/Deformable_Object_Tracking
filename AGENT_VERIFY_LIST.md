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

10. CogVideoX distillation: before `cache_kubric.sh`, check that the lean fp16 teacher (`cogvideox_distill/teacher.py`) matches DiTallTracker's `DiTFeatures` on a real clip (cosine and match KL; see the plan's Measurements). The `quick_dit` head is only reusable with students if this holds

11. CogVideoX distillation: after the first `cache_kubric.sh` shard, open a few cache files and check that the frames, Q/K and Kubric tracks line up (e.g. frame 0's Q at a track's start matches K near the track in later frames)

12. CogVideoX distillation: `cache_real.sh` reads `data/real_videos`, whose source has not been chosen (DAVIS-2017 train, YouTube-VOS or the deformable-object training split); it must not contain the 30 TAP-Vid-DAVIS evaluation videos

13. CogVideoX distillation: the student-only augmentations in `cogvideox_distill/data.py` are meant to differ from the 4 DAVIS-C corruptions; look at a few augmented clips to check their severities are sensible
