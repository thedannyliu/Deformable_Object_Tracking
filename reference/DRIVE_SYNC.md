# Drive material synchronization

Snapshot: **2026-10-12**, from the user-provided
[World Model x Trackers folder](https://drive.google.com/drive/folders/1aU_TGr2D_AkkfE7YCJfBispyp5XxL5Hw).
This is a read-only reconciliation into the repository; source files and sharing
settings in Drive were preserved. Sync is a dated snapshot, not an automatic job.

## Source inventory

Root metadata is in [drive_manifest.json](materials/drive_manifest.json).
Readable text for all seven documents is preserved beside it. The Office files
are stored PPTX binaries, not native Google Slides; extraction includes readable
slide/notes text, not a guarantee of complete layout, charts or embedded videos.

| Source | Role and reconciliation |
|---|---|
| [Deformable Manipulation Tracking Review](https://docs.google.com/presentation/d/1m4zb4D6hlzifkh5HwmuJo0T-0Qr_r6O8/edit) | Modified Sep 24; expanded scope and manipulation taxonomy; [text](materials/Deformable_Manipulation_Tracking_Review.txt) |
| [PhD Progress EN](https://docs.google.com/presentation/d/1mp_0ZmLEcfIrEeavmTGmjq8B050GzSTU/edit) | Modified Sep 24; corrected L40S and explicit validity limits; [text](materials/Deformable_Tracking_PhD_Progress_EN.txt), [local results](../docs/experiments/2026-09-17-l40s/RESULTS.md) |
| [Trackers Audit 0907](https://docs.google.com/presentation/d/1m17Eu1KcGRk69duUWZBpYv3SoNPf1GdY/edit) | Six-clip table and named video mapping; [text](materials/Trackers_Audit_0907.txt) |
| [Six-clips Posters](https://docs.google.com/presentation/d/1kiNgPrsO107aYp5kAQ4-BhSFFJ_fKAU-/edit) | Lightweight sharing version; [text](materials/Trackers_Audit_EN_6clips_Posters.txt) |
| [Trackers Audit 0908](https://docs.google.com/presentation/d/1_I0du7-7iCo6VbYYm1ARP5i99tvB8FH_/edit) | Six-clip presentation; [text](materials/Trackers_Audit_0908.txt) |
| [Trackers Audit](https://docs.google.com/presentation/d/1ak_H28t3vRNDn-_ab-5-JpdFE_qoqI4o/edit) | Earlier three-clip audit; [text](materials/Trackers_Audit.txt); retain as historical |
| [World Models × Tracking Review](https://drive.google.com/file/d/1VoCppg-K0yvZwR4bLh1Q4QBVziqkOKR0/view) | Earlier literature context; [text](materials/World%20Models%20x%20Tracking%20Review.txt); publication labels are a historical snapshot |
| [Tracking Audit Videos](https://drive.google.com/drive/folders/1vx4JfPcTseNbYBTgK-UfyCYqarqR9fzs) | Recursive metadata lists 90 MP4s under six clip folders; [inventory](materials/drive_video_inventory.json), [video index](materials/VIDEO_INDEX.csv), [48-entry PPT map](materials/PPT_VIDEO_MAP.csv), [viewing guide](materials/VIDEO_README.txt) |

## What was brought into the research reference

The Sep 24 review distinguishes material identity, shape, canonical/semantic
correspondence and affordance. It organizes manipulation into state/dynamics,
correspondence/skills, affordance/scene adaptation and direct policies. Actions
such as unfolding can reduce perceptual ambiguity; complete tracking is not a
universal prerequisite for manipulation.

For tracking, it motivates persistent material connectivity distinct from
temporary contact, appearance/canonical cues, contact information, material
response, visibility and uncertainty. These are candidate information sources,
not an implemented combined method or established novel contribution.

The comparison of general trackers and structured deformable methods must retain
their different inputs and assumptions. TrackDeform3D edge-length error or surface
Chamfer distance does not measure temporal material-point identity. The project
reference and next-stage protocol adopt that distinction.

The progress deck records the SpatialTracker correction and preserves limitations
on sparse occlusion evidence, geometry lifting, smoothing and downstream claims.
The older six-clip decks agree with the local dated comparison's rounded group
scores. Their videos are review aids, not an additional independent dataset.

## Verification boundary and future updates

[sync_validation.json](materials/sync_validation.json) records whether parsed
Drive/local video-index rows match and whether local source MP4 SHA-256 values
match those stated by the Drive index. This does **not** compare remote binary
bytes; remote videos and presentation rendering were not independently replayed.
Original single-annotator sparse GT remains the numerical reference. The new
qualitative notes are a separately attributed evidence layer.

To refresh: list this exact folder and all video subfolders, record IDs/MIME/
modified times, fetch changed readable documents, update manifests and compare
claims against local protocols. Recheck checksums and point/frame identities.
Retain dated provenance when changing conclusions; don't silently replace earlier
experimental evidence with newer slide wording. Verify publication/venue claims
against primary papers before using them in a new manuscript.
