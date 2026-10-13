# Paired material cue and repeated-update results

Same original timestamps, material IDs, camera, lighting, GT and initial queries. Procedural material texture and repeated identical images are controlled synthetic inputs. Independent unit: asset-motion. Two released causal trackers; no training.

| Primary candidate-union contrast | Eligible sources | Difference (pp) | Family-adjusted 97.5% CI (pp) |
|---|---:|---:|---|
| texture effect | 12 | 10.97 | [5.15, 17.14] |
| repeat effect | 12 | -0.94 | [-5.45, 3.04] |

Candidate union uses GT for scoring and is not a deployable selector. Correct+visible and per-model outcomes are separate. Repeats change compute and memory time span without adding physical observations; this is not an isolated FPS intervention. Artificial texture gains do not establish real-world transfer. Raw attempts and overlays remain local.

[Overlay review](../../../results/material_cue_controls_20261013/fresh_review/review.html). See results.json for per-source denominators and secondary outcomes.
