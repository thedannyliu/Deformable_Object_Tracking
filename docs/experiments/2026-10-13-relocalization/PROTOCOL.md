# Strong baselines and automatic relocalization development pilot

Authorized 2026-10-13. No training. Six existing clips are development diagnostics,
not held-out tests. Original point queries only for all new non-oracle inference.
Wiping starts at prepared frame102; no frame120/282 GT enters inference.

1. Run released TAPNext++ and Track-On2 DINOv2 from original queries, full clips.
   Attempt ReTracker official weights; record access failures rather than substitute
   an unverified checkpoint. Native configurations differ: this is a system comparison.
2. Fixed original DINOv2 appearance search: global top5 separated candidates,
   local grayscale patch refinement. A prescribed frame282 diagnostic isolates
   localization with privileged timing only; use GT only to evaluate top1/top5.
3. Add bounded reliable history: keep original immutable, add at most8 views,
   every8frames only after visible local prediction and independently verified
   descriptor/cycle agreement. No query labels or future frames are read.
4. Add support-point consensus and candidate verification: initial eight nearby
   patch supports, nonrigid appearance correspondences, local affine consistency
   as a soft validation heuristic. This is not material topology ground truth.

Automatic variants use TAPNext++ as a causal local tracker on the wiping p1 query.
Include no-reset matched-single-query control. Missing/hidden predictions retain
position evaluation. New-baseline original-query runs keep the full original set;
single-query ablations must be distinguished from these runs.

Frozen development choices (not tuned after metrics): cosine>=0.75, separated
candidate margin>=0.03, reverse descriptor match within8 normalized pixels,
NMS radius8 normalized pixels, support agreement radius8, >=3of8 valid supports;
memory admission additionally needs local prediction agreement within4 normalized
pixels. Memory at most8 plus original. Recovery checks after3 consecutive hidden
or disagreeing frames; >=8frame reset cooldown. Preserve rejected proposals.
Candidate verification does not use future GT. Ambiguous evidence is rejected.

Inference and scoring are separate scripts. Evaluate original sparse v0 per clip,
reviewed initial16 and both wiping follow-up windows separately; do not merge v0
with new dense adjudication. Report EPE, PCK4, visibility, missing positions,
reset counts and admission counts. Candidate recall@5 is evaluation only, never
select a candidate using its GT error. A frame282 search is not an automatic
trigger result. Output confidence is not a calibrated probability.

Primary sources: official google-deepmind/tapnet TAPNext++ release; gorkaydemir/
track_on branch track-on2; re-tracker/ReTracker. Graph/history recovery predates
this work (Chi & Berenson arXiv2101.00733). No novelty or generalization claim.

Compute: existing H100 allocation6236387,4CPU/64GB. Source/checkpoint hashes and
errors retained. Track-On2 uses MMCV2.2.0 official PyTorch reference deformable
attention on CUDA instead of compiled extension; all operations execute and
calls are counted. This is an explicit implementation adaptation, not kernel
parity-certified against the unavailable binary. Do not compare runtime as a
native optimized speed benchmark.
