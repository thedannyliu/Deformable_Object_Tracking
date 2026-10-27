# Frozen evaluation and interpretation rules

Registered before any main held-out model scores. Test-feature extraction is
reference preparation, not fitting or model selection. Failed rigid V1/V2
physics remain negative evidence; primary rigid sources use V3, rope uses V1.

Each kind has 100 independent test sources, source-disjoint from600train/100val.
Three model-training seeds are repeated measurements. Average seed-level effects
within each physical source before source bootstrap/permutation. Frames, points,
durations and training seeds never multiply the independent sample size.

Position metrics preserve the eight original material IDs without alignment or
nearest-neighbor reassignment. Score every physical point, including points
hidden in the observation. Missing/nonfinite positions receive normalized error1;
primary normalized EPE is clipped at1, with unclipped finite EPE, coverage and
PCK(.05×object scale) reported separately. Rigid scale.36m, rope.6m. Visibility
is a separate learned readout; only known visibility labels enter its scored
denominator. It never gates position scoring. Physical GT remains valid even
when image visibility is ambiguous.

Forecast initialization observesRGB0..31; IWS directly encodes23..31. Predictions
cover32..95 at10Hz. Occlusion lengths0/4/5/9/10/18/20/36/40 are measured at the
same source times. Fixed windows32–35,36–40,41–49,50–71,72–95 permit paired
comparisons; masked and first-five-unmasked windows are additionally reported.
The latter are dense-frame diagnostics, not recovery claims from sparse labels.

## E4: state readout

Reference-domain ridge/MLP readouts establish visible-image calibration. Their
generated-domain transfer is explicitly separated from probes fitted on native
generated states. Generated probes use64train sources/model at lengths0/18,
frame stride4, and100validation sources; no test rows. Current latent and all
nine ordered bank slots are spatially pooled8×8 and fitted with ridge or a
two-hidden-layer256-wide MLP,2000updates. Validation chooses ridge penalty from
.001/.1/10/1000 and ridge-vs-MLP, using source-macro position error.
Full-bank probes retain slot order; spatial pooling is a stated limitation.

Whole-source label shuffle within motion stratum shares bank architecture,
initial weights and batch draws. Controls include action-only (both600-source
reference fit and matched64-source fit), current observation, estimated last
seen, estimated constant velocity and privileged GT-last-seen. The latter is an
oracle bound and excluded from main model comparisons.

Primary H1 compares the generated-bank readout against the strongest control
selected on **validation**, among action-only/action-matched64/estimated-last-seen/
estimated-velocity/generated-shuffled, for occlusion-trained models, length18,
masked window. Select separately per kind and model seed; freeze before test.
Use paired source effects, two-sided sign permutation with10000draws and Holm
correction across the two object-kind tests. Report all controls even when the
primary comparison is negative. Failure of this probe is not proof that no
information exists; exact full-bank collisions in E5 provide a stronger necessary
information check. A successful position probe does not validate manipulation.

## E5: causal interventions

Forty disjoint source pairs per kind use fresh seeds21000–21079, alternating
static/moving pairs; no contact pairs with differing controls are silently pooled.
Actions and actual externally masked observations32..71 must match bitwise.
Report physical-state contrast without selecting or resampling pairs. Native
forecasts do not receive the masked observations; this is history-conditioned
forecasting, with an explicit observation-equality audit.

At50 compare native, exact sham, swap-old8 (latest latent fixed), swap-all9,
decode/uint8/re-encode roundtrip, correct observed-frame31 anchor and wrong-world
frame31 anchor. Actions, slot count and RNG remain fixed. Complete swap must
reproduce the donor trajectory; sham must reproduce recipient exactly. Swapping
all slots and roundtrip also change the current latent and have distinct causal
interpretations. Length0 native/sham/roundtrip isolates ordinary codec damage.

Primary physical readout is the E4 generated-current probe; reference-domain
readout error is retained separately. Pair-level effects average both members
and three training seeds first; bootstrap40pairs. Report bank distances using
all native latent entries, not only the pooled probe. Nonzero bank distance can
encode nuisance variables and alone does not establish useful physical memory.

## E6: memory improvement and rigid/deformable comparison

Stateless FF, GRU and eight persistent slots share64train sources, final2000
updates, batch4,96-frame unroll, lengths0/18, auxiliaryXYZ/visibility/latent labels
and frozen occlusion-trained IWS backbone. Native IWS executes every closed-loop
step; memory residuals enter its next history. No physical-state GT initializes
memory. All methods process the same visible0..31 burn-in. Architecture audit
requires parameter and dominant linear/recurrent MAC ratios<1.05; measured
ratios1.01283/1.04891. These analytical MACs exclude nonlinearities, memory traffic
and kernel latency, which are reported separately. Module durations above18 are
extrapolation; the base IWS has broader corruption training.

Primary H3 compares each recurrent method with the matched FF control in masked
EPE at lengths18/40, two kinds: eight predeclared tests. Average model-seed effects
within source, use10000sign permutations and Holm correction within this family;
bootstrap10000source resamples for effect intervals. First-unmasked error, RGB,
IoU, visibility and timing are secondary. The original IWS comparison has less
auxiliary supervision and is reported separately from the matched FF contrast.
Negative improvements remain results.

H2 uses per-source occlusion penalty relative to length0, with source/seed pairing.
Report motion regimes separately. A secondary common-support analysis bins
normalized physical31→50 displacement (<.01,.01–.05,.05–.15,≥.15), clean known
visibility fraction (<.25,.25–.75,≥.75), and contact steps32–72 (0,1–5,>5).
Retain strata with≥3sources of each kind, weighted by the smaller source count;
report all unmatched sources separately rather than removing them from primary
tables. Different geometry, planar rigid constraints and contact paths prevent
an unconditional causal claim that deformability itself requires more memory.

All checkpoints, package/source/config hashes, precision, GPU, operation counts,
coverage and timing scope are recorded. A submitted job, finite training loss or
good RGB metric alone cannot pass these scientific comparisons.
