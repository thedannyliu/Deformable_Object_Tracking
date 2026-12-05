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
