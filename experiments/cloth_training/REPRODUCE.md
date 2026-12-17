# Reproduce the cloth-tracking ablations

Run these commands from `experiments/cloth_training/`. Table 3 uses the Python standard library. The additional analyses require NumPy.

| Command | Output |
| --- | --- |
| `python reproduce_team_table.py` | AJ, large-motion PCK@4, return PCK@4 and correct-visible returns for eight training configurations |
| `python reproduce_tables.py` | Paired AJ differences by appearance for the training domains, tracking recipes and visibility rules |
| `python check_confidence_interaction.py` | Effects of the four-pixel and five-radius confidence targets under static and temporal visibility rules |

The paired analysis resamples garments within category 2,000 times. Uniform and textured renders of the same garment share the same motion and queries. The [frozen evaluation plan](evidence/frozen_evaluation_plan.json) and [training manifest](evidence/training_manifest.json) identify the evaluation and training units. The separate 24-garment reserve was selected for the visibility-rule comparison. Confidence-target results on this reserve are secondary.

To regenerate scores from saved predictions, use the [training and asset setup](TRAINING.md), then run `python course_project/score_cloth_events.py`. The scorer checks query IDs and ground truth hashes before writing the per-garment and summary CSVs under `evidence/`.
