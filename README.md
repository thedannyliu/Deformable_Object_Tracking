# Deformable Object Tracking

Can a tracker follow the same point on a garment after a fold hides it? We evaluate point location and visibility on 96 held-out VR-Folding garments, each rendered with uniform and textured fabric.

| Experiment | Result on VR-Folding |
| --- | --- |
| [Diffusion features](models/DiTallTracker/README.md) | At 2,000 fine-tuning steps, AllTracker scored 48.95 average Jaccard (AJ). Adding CogVideoX attention features gave 48.81. |
| [Learned recovery](docs/LEARNED_RECOVERY.md) | Learned gates correctly restarted 50 of 70 accepted proposals, compared with 13 of 23 for hand-tuned gates. Overall AJ rose by 0.16 percentage points. |
| [Training on cloth](experiments/cloth_training/README.md) | At 25,600 steps, switching WAN + AllTracker from Kubric to cloth raised correctly localized and visible returns from 6.66% to 22.72%. Native AllTracker had the higher overall cloth AJ (41.76 vs. 37.05). |

## Reproduce the training results

Run from the repository root with Python 3. The command reads the bundled per-garment scores and prints Table 3. It requires only the Python standard library.

```sh
python experiments/cloth_training/reproduce_team_table.py
```

For inference on a new clip, see the [benchmark quickstart](docs/USAGE.md). The [evaluation protocol](docs/experiments/2026-10-28-vr-fair100/PROTOCOL.md) describes how queries, ground truth and held-out garments were selected.
