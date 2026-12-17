# Training trackers on folding cloth

We compare Kubric and VR-Folding supervision for two trackers, then test how tracking-head initialization affects adaptation to cloth.

| Model | Training comparison |
| --- | --- |
| Native AllTracker and WAN-1.3B + AllTracker | Each model starts from its own 496-step Kubric checkpoint. Both training domains receive 25,600 total updates. |
| CogVideoX-2B + CoTracker3 | Released DiTracker initialization vs. fresh tracking weights, with 3,968 cloth updates each. |
| CogVideoX-2B + AllTracker | Fresh tracking weights and the same 3,968 cloth updates. The two heads use different resolutions and refinement counts. |

## Results

From the repository root, run the following with Python 3 to reproduce all eight rows of Table 3:

```sh
python experiments/cloth_training/reproduce_team_table.py
```

The [per-garment scores](evidence/cloth-event-per-asset.csv) cover 96 garments under two appearances. Each score averages garments within category, then gives equal weight to each category and appearance. For reappearance metrics, 93 garments have eligible events. Return PCK@4 measures position error below four pixels in the first five visible frames after an occlusion. The joint metric also requires the tracker to report the point as visible.

See the [training setup and schedules](TRAINING.md), [ablation results and commands](REPRODUCE.md), and [raw-prediction scorer](course_project/score_cloth_events.py). Confidence intervals describe variation across test garments at fixed weights. Each long training configuration used one trajectory.
