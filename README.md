# Deformable Object Tracking

Can a tracker follow the same point on a garment after a fold hides it? We evaluate point location and visibility on 96 held-out VR-Folding garments, each rendered with uniform and textured fabric.

- [Diffusion features](models/DiTallTracker/README.md) — add CogVideoX matching costs to AllTracker.
- [Learned recovery](docs/LEARNED_RECOVERY.md) — verify proposed restarts after occlusion.
- [Training on cloth](experiments/cloth_training/README.md) — compare training domains and tracking heads under matched update budgets.

## Reproduce the training results

Run from the repository root with Python 3. The command reads the bundled per-garment scores and prints Table 3. It requires only the Python standard library.

```sh
python experiments/cloth_training/reproduce_team_table.py
```

For inference on a new clip, see the [benchmark quickstart](docs/USAGE.md). The [evaluation protocol](docs/experiments/2026-10-28-vr-fair100/PROTOCOL.md) describes how queries, ground truth and held-out garments were selected.
