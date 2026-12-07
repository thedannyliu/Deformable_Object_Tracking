# Work-In-Progress to Add to README

### Rachel: PACE Ice

- these are the commands I actually ran for the environment setup:

```bash
conda clean --all
unset CC CXX F77 FC MPICC MPICXX MPIF77 MPIF90 CPATH LIBRARY_PATH CMAKE_PREFIX_PATH PKG_CONFIG_PATH
export PIP_NO_CACHE_DIR=1
bash models/DiTallTracker/scripts/setup_env_pace_ice.sh
# activate newly created environment
conda activate ditalltracker
export PYTHONPATH=$PWD/models/DiTallTracker:$PYTHONPATH
```

- download data

```bash
export HF_HOME=/tmp/$USER/hf
python models/DiTallTracker/scripts/download.py --what weights cogvideox kubric24 davis
```

- submit training run

```bash
# quick training experiment
sbatch models/DiTallTracker/training/training_scripts/train_quick.sh

#
```

- submit evaluation run

```bash
sbatch models/DiTallTracker/scripts/eval.sbatch checkpoints/ditalltracker/lora_8h
```

- check results

```bash
conda activate ditalltracker
tensorboard --logdir checkpoints/ditalltracker --port 6006 --bind_all
ssh -L 6006:atl1-1-01-001-01-0:6006 -N <user_name>@login-ice.pace.gatech.edu
```
