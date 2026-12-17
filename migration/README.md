# Restore training assets

Run from the repository root. To clone the pinned external tracker sources:

```sh
SKIP_WEIGHTS=1 bash migration/restore_untracked.sh
```

To also restore the trained DiTallTracker checkpoints and prepared VR-Folding clips, use an account with access to the corresponding Hugging Face repositories:

```sh
hf auth login
HF_USER=REPOSITORY_OWNER bash migration/restore_untracked.sh
```

The [upload script](upload_untracked.sh) inventories local assets for maintainers moving an existing training workspace. Public weights and datasets can be fetched with the [DiTallTracker setup](../models/DiTallTracker/README.md).
