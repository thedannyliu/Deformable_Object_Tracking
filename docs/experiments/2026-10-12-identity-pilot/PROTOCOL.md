# Material identity pilot — two-week diagnostic protocol

Status: engineering audit and review tooling implemented; human adjudication and
oracle inference pending. No training. All six existing clips are development
diagnostics, not a held-out test set. Main question: can the same material point
be recovered after occlusion/folding, without confusing visibility with identity?

## Week 1: evidence and adjudication

Use the four original methods: VGGT + TAPIP3D **continuous**, CoTracker3 online,
BootsTAPIR, AllTracker. Check frozen query arrays, point IDs, source/protocol hashes,
array length, image dimensions, prequery masking, reference source-frame mapping,
and initialization residuals. A structural pass does not certify query placement
on material, source-to-prepared RGB pixel equivalence, or execution of every model
operation. Saved predictions do not contain per-update tensors; window schedules
alone cannot explain stationary tracks.

Select two candidates per clip from v0 reference only. Choose chronologically
first/last hidden-to-visible transitions, preferring two with complete 16-frame
follow-up if available. Ambiguous/unlabelled states break adjacency. If fewer
than two transitions exist, use maximum displacement from query and minimum
visible inter-annotation speed controls, respectively. These are motion/stability
**proxies**, not confirmed event boundaries. No model scores enter selection.

This produces nine reappearance candidates, two motion-control candidates and one
stable-control candidate. It does not force a nonexistent cube occlusion event.
The v0 labels contain 25 point-level transitions overall, clustered within six
clips; they are not 25 independently verified physical events.

Reviewer workflow: original query RGB → unoverlaid event RGB → material identity
definition → first identifiable reappearance → anchor plus up to 16 subsequent
frames. Labels: visible with position, occluded, out_of_frame, ambiguous; never
invent hidden positions. Choose surface_side or through_thickness explicitly.
Semantic landmarks can be reviewed but cannot enter a material-point oracle.
The interface hides model outputs; this does not undo a reviewer's earlier
exposure to predictions and is not a claim of independent blinded adjudication.

Candidate anchors may be adjusted ±8 prepared frames in the review pack. If the
true event lies outside that interval or identity is uncertain, leave unconfirmed
and note why; revise/version the candidate pack instead of forcing a boundary.
Frames displayed extend before/after the candidate, and show the original query.
The UI exports original source-frame IDs from frame_mapping, not inferred FPS.
Wiping's query remains at prepared frame 102. ALOHA source frame numbers include
the original 250-frame offset. End-of-video windows keep their actual length.

V0 is immutable. Dense review JSON is a new separately attributed artifact.
Confirmation requires reviewer ID, identity convention, a visible anchor, exact
source-frame correspondence and consecutive reviewed states. Unknown frames may
be ambiguous; they do not enter denominators. Every edit invalidates confirmation
where it changes position/state/identity. Export backups explicitly.

## Week 2: privileged feasibility probe

AllTracker and CoTracker3 only. For confirmed material reappearance events:

1. Original predictions: unchanged cached full-sequence runs.
2. Hidden-coordinate inspection: same coordinates, score localization independently
   of predicted visibility; this is a diagnostic view, not another model.
3. Oracle requery: supply the reviewed same-material point at the visible anchor,
   reset the model and infer through the last reviewed follow-up frame.

The oracle receives extra future GT relative to original initialization. It also
changes temporal context/history, truncates follow-up and changes joint human
query count. It tests whether tracking can continue from a supplied correct point;
it does not isolate memory or establish a fair method improvement. Preserve native
adapters, checkpoint hashes and seed 0. Run each event/model in its own process.

The anchor is excluded for **both** conditions. Evaluate exactly the same reviewed
next 16 frames, or fewer at the clip end. Position uses visible GT even when the
prediction is hidden. PCK at 1/2/4/8/16 pixels in 256-normalized coordinates counts
nonfinite predictions as failures; finite EPE includes its denominator/coverage.
Report visibility confusion separately. No interpolation or recovery-latency
claim from v0. Identity switches need post-blind human inspection of prediction
targets (same material/background/other object/other material/uncertain); PCK
alone does not prove identity. Fill the separate post-blind assessment CSV.

## Decision gates

- If the oracle continues tracking reliably: investigate reidentification and
  appearance memory before adding a graph; this is a motivation, not attribution.
- If it fails quickly despite a confirmed anchor: prioritize correspondence,
  deformation and texture diagnostics.
- If coordinates are reasonable but visibility is wrong: investigate confidence,
  not a claim of recovered material identity from threshold changes alone.
- If people cannot establish identity: prioritize independent GT acquisition.
- If implementation/query errors explain failures: repair and re-establish baselines.

Require reviewable examples across at least three clips before scaling a mechanism
into the next research phase. Do not rank methods or claim significance on this
purposively selected event set. New independent sources are reserved for later
method validation. No automated process may mark human review complete.
