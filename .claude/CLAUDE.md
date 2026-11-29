# Spatial LLM Project

## Agent-User Interactions

### Agent Usage

Whenever a new feature is introduced through agents, add a 1-2 sentence explanation to AGENT_USAGE.md.

### Code Verification

Whenever it is important add to [AGENT_VERIFY_LIST.md](../AGENT_VERIFY_LIST.md) after adding new features to make sure that the user verifies code or outputs.

### Explaining to User

If asked about code, include links to specific lines of code where features are implemented.

When using information gathered from the web, always cite your sources.

## Environments

On the skynet cluster (conda, `setup_env.sh`): build any environments (especially those that use CUDA) using slurm batch scripts instead of using current node resources. Identify whether a GPU would be useful for such builds and ask the user to start slurm script themselves.

On the NixOS workstation (`flake.nix`, `setup_env_nix.sh`, `.venv/`): there is no Slurm; environments may be built and used directly on the machine.

## Training

When asked to create a training script for a new experiment, instead of editing the old script, copy over the code to a new file with a short but relevant name for the experiment.

## Evaluation

Ensure that all evaluation metrics are defined in the same place.

## Visualization

Web visualizers must leave the page as-is when the user takes a screenshot: never collapse, hide, or rearrange panels/cards/sidebars in response to screenshots.

## Version Control

When moving files in a git repo, use `git mv`.
