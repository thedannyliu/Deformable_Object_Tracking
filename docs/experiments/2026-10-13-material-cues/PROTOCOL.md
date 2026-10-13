# Material cues and update opportunities: paired controls

Authorized 2026-10-13 after completed four-baseline GT scaling and the released
custom4 verifier. No new training. Initial plan queued GPU inference after the matching DINOv3 batch.
Amendment before fresh inference: user supplied a second owned allocation6236383,
H200 on atl1-1-03-017-2-0, ending20:56:54EDT. Cue runs are serialized
on that GPU while DINO matching continues on H100/6236387. CPU preparation may
overlap; timing scope records it. A4hour fresh budget with2x development timing
margin leaves allocation/preparation headroom; source count is frozen before fresh
inference. No hypotheses, conditions or thresholds changed. See allocation.json.

## Questions and fixed interventions

H-cue: lack of stable material appearance contributes to low candidate availability.
Keep the exact same mesh motion, camera, light, material IDs, query coordinates and
geometric reference; change only cloth albedo to a canonical procedural field.
Six sinusoidal components, seed0, amplitude64 RGB units, canonical coordinates
normalized by maximum canonical extent, spatial frequencies uniform4–12 cycles.
Texture parameters never depend on query IDs, failure positions or future tracks.
Perspective-correct interpolation makes the field follow material coordinates.
Zero-amplitude replay must match EVERY original RGB frame byte-for-byte.
The synthetic input treatment is an artificial material-cue control, not a
deployable tracking method, original VR-RGB benchmark or evidence of real-world gain.

H-update: extra recurrence on the same observation can improve recovery.
Repeat each supplied RGB frame exactly3times, with no new view or interpolation.
Score the first and last copy against the original GT/source timestamps; exclude
the whole original query frame. Duplication never adds independent GT samples.
This changes compute, memory updates and the physical-time span of fixed memory;
it is not an isolated frame-rate, update-latency or memory-mechanism intervention.
The actual inter-pose jump remains unchanged. Do not describe repeats as denser
physical motion observations or future-GT refinement.

Factorial conditions: uniform1, texture1, uniform3, texture3. Strictly causal
TAPNext++ and matching released Track-On-R, same8initial queries, native settings.
GT topology/depth/coordinates after initialization never enter inference.
Initial appearance cues and surface identity are evaluated under the same
two-sided thin-shell material-reference contract as the corrected renderer.

## Development, fresh sources and exclusions

Development: the two existing VR assets05797 and00369. These are already exposed
development sources. Validate renderer parity, attachment, hashes, query/timeline
mapping and actual model operations before computing development effects.

Fresh candidate inventory: first8Tshirt and8Trousers asset IDs in pinned official
ZIP order, one motion per asset, all available exports<=128. Exclude all10prior
assets and the00068example. Reuse cached central ZIP directory; numeric members
remain CRC verified. Freeze candidate list before model inference.

Choose the first6reference-valid assets per category from this16candidate list.
GT-quality failures are retained and reported, never replaced based on scores.
Initial queries are frozen from FIRST-FRAME pixel-proxy selection, then continuous
material-ray reference validates them; full-pose consistency changes reference
equivalence only. A failed initial reference gate is a data exclusion, not an
opportunity to choose another point using future GT. No unseen source is used to
tune amplitude, frequency, repeat count, thresholds or model config.

If fewer than12sources validate, report actual coverage and exploratory results;
do not acquire until significance. These are simulator garment assets, not new
real trials or independent views of the same asset. Archive the initial plan and
all preparation failures. Timing-only limits may reduce the fixed sample count,
before any fresh metric is read; matched conditions must remain complete.

## Measurements and inference

Primary: source-paired difference in GT-privileged TWO-TRACKER candidate union
PCK4 on known-visible positions displaced>=16normalizedpixels from the query:
texture1 minus uniform1, and uniform3(last copy) minus uniform1.
Candidate union is a diagnostic upper bound, not a deployable selector trajectory.
Per-model PCK1/2/4/8/16, correct+visible4, missing rate, native AJ_RD on the common
GT timeline, GT-defined recovery and stationary controls are reported separately.
Position remains evaluated when predictions are hidden; missing is failure.

Secondary: texture×repeat interaction, first-versus-last repeated-copy improvement,
and transition-displacement>=4normalizedpixels (requires position GT at both
adjacent original frames). Keep motion-from-initial and adjacent-step motion separate.
Texture does not certify material identity under projection overlap; later
separation and reference validity remain necessary.

Independent unit is garment asset-motion. Primary paired bootstrap10000,seed0,
95% descriptive bounds plus2-comparison family-adjusted97.5% bounds. Target
meaningful effect5percentagepoints. No per-frame significance, no iterative
sample expansion until positive. Category/source denominators accompany results.
Small or wide-CI results cannot establish absence of an effect.

Record full query/reference/input/renderer/checkpoint/config/commit hashes, seeds,
environment, source mappings, actual command/exit code, native attention calls,
Slurm6236383/H200 (new conditions), original cached H100 provenance, timing
and peak memory. Costs include repeats and model loading;
no claim of optimized throughput. Overlays use common original timestamps and
show hidden predictions hollow. Human observations do not silently edit GT.

## Procedural guidance

The tracking-research skill and scientific-critical-thinking skill informed
contract and confound checks. Software guidance citation, verified against the
current arXiv record (v2,2026-09-02; citation resolves current record):
Kassis, T., Agarwal, V., He, Y., Patel, D., & Brueckner, A. M. (2026).
[Scientific Agent Skills: A Library of Procedural Knowledge for Research Agents](https://doi.org/10.48550/arXiv.2609.00065).
This acknowledges procedural guidance, not evidence that the present experiment
or those skills have validated tracking performance.

## Timing amendment before any fresh inference

All12development invocations succeeded. First invocation per model is treated
as reported cold-start/warmup; fit max cost across ALL five subsequent
development invocations per model. This timing-only rule is fixed before fresh
inference and does not depend on development accuracy. Fresh count uses2x
forecast and min(requested4hour budget, remaining allocation minus20minutes
overlay reserve). Cold-start measurements remain in runtime_decision.json.
The waiting manager step6236383.1 was stopped (exit137) before fresh inference
to apply this forecast; development predictions remain intact.
