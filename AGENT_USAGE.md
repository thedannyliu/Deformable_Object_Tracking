# Agent Usage

Short explanations of features added by agents.

- **DiTallTracker env and downloads** (`models/DiTallTracker/scripts/`): `build_env.sbatch` builds the `ditalltracker` conda env (AllTracker + DiTracker's diffusers fork) as a CPU Slurm job, and `download.sbatch` fetches the AllTracker weights, CogVideoX-2B, Kubric and TAP-Vid-DAVIS into the git-ignored `checkpoints/` and `data/`. Usage is in `models/DiTallTracker/README.md`.
