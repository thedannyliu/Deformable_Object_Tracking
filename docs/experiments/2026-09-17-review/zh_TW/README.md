# Traditional Chinese deck aligned with the latest English version

This is a new 37-slide translation of the latest English deck, not a re-export of the historical Chinese deck. It preserves the English sequence, executive summary, tracker overview on slide 3, evidence matrix on slide 23, all-white backgrounds, removed corner labels, corrected SpatialTracker results, and same-device L40S evidence.

Every slide includes Traditional Chinese speaker notes embedded in the PPTX. The same notes are exported as `SPEAKER_NOTES_zh_TW.md`, with page titles and source links. Notes explain metrics, controls, interpretation, negative results, uncertainty and proposed work. They incorporate the attention-validity correction and avoid the superseded SpatialTracker branch-level conclusion.

## Build

```bash
.venv/bin/python scripts/build_phd_progress_zh_from_english.py
```

The input is `results/phd_progress_20260917_english/Deformable_Tracking_PhD_Progress_EN.pptx`. Translations are keyed to its exact text in `slide_translations.json`; final-page notes are in `speaker_notes.json`, with the authored text also retained in `speaker_notes_source.md`. The builder fails if source text is missing from the translation map.

## Deliverables

Under `results/phd_progress_20260917_zh_TW/`:

- `Deformable_Tracking_PhD_Progress_zh_TW.pptx`: editable text, 37 embedded Chinese notes, two embedded videos.
- `Deformable_Tracking_PhD_Progress_zh_TW_Preview.pdf`: shared-layout preview, not native Office rendering.
- `SPEAKER_NOTES_zh_TW.md`: standalone Chinese speaker notes.
- `Six_Tracker_Evidence_Table_zh_TW.pdf`: the detailed six-method matrix.
- `index.html`: slide previews, expandable Chinese notes and playable comparison videos.

Original chart labels and video-panel method/metric identifiers remain unchanged; slide text and Chinese notes explain them. All image/video bytes are checked against the English PPTX. Font glyphs, slide count, page numbering, notes presence, white backgrounds, removal of corner labels and ZIP integrity are verified. Artifact hashes and the English source hash are recorded in `validation.json`. Generated binary artifacts remain in ignored `results/`; scripts, translations, notes, records and hashes are tracked in Git.
