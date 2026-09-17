# English PhD progress deck

English adaptation of the completed Traditional Chinese progress review: 29 core slides and eight backups, with editable text, English speaker notes, source links and two embedded H.264 videos. The first slide is an executive summary, as requested. The user also requested a same-hardware L40S comparison; the frequency plot and throughput table use the separately recorded replay in [the L40S experiment record](../../2026-09-17-l40s/PROTOCOL.md).

`slide_translations.json` maps source text to concise academic English. `speaker_notes.json` preserves metric definitions, mechanisms, negative results, evidence limits and literature sources. `scripts/build_phd_progress_english.py` starts from the frozen source PPTX, preserves its figures/media and numerical tables, reflows English text, replaces the first slide and updates the frequency, throughput and native-3D comparison, with explicit 2D / 3D labels. The original SpatialTracker inference silently skipped unsupported FP32 attention; its interpretation is withdrawn and replaced with validated corrected inference. See [the correction](../../2026-09-17-l40s/SPATIAL_CORRECTION.md). It refuses a final export without all 72 L40S comparison runs.

Rebuild after the L40S evaluator completes:

```bash
.venv/bin/python scripts/prepare_l40s_media.py
.venv/bin/python scripts/build_phd_progress_english.py
```

Outputs: `results/phd_progress_20260917_english/`, including editable PPTX, PDF layout preview, HTML preview, English notes and a one-page six-method comparison PDF. The PDF is a shared-layout rendering, not a native PowerPoint or LibreOffice export. Native Office font substitution can change layout.

## Delivery validation

Completed 37 slides (28 core + 8 backup), with two embedded H.264 videos. Slide 1 is the executive summary; slide 23 labels all six methods as 2D or 3D trackers and states that 2D-to-3D evaluation uses external depth. The frequency and timing pages use 72 valid runs on the same physical L40S. SpatialTracker scores use RNG-preserved corrected attention. Automated validation checks English text/notes, font glyphs, slide numbering, ZIP integrity, embedded-video count and artifact hashes; updated pages were visually inspected. See `validation.json` and `SLIDE_NOTES_EN.md`. Generated binary artifacts remain under the repository-ignored `results/` directory; build code, benchmark scores, provenance and artifact hashes are tracked in Git.

## Presentation style revision

Removed the complete upper-left “PHD PROGRESS / …” text box from every slide and set all 37 slide backgrounds to pure white. Recolored the executive summary text and cards for contrast on white. Regenerated the PPTX, PDF preview, one-page tracker table, HTML previews and artifact hashes. Validation checks white backgrounds and absence of the corner labels on every slide.

## Tracker overview before results

Added a concise design comparison as slide 3, immediately after the causal framing and before datasets, metrics and results. It introduces all six trackers by 2D/3D output, required inputs, main tracking signal and implications for deformable objects. It separates design facts from empirical rankings and emphasizes material identity versus surface/shape consistency. The detailed evidence matrix is retained as slide 23. The deck now has 29 core slides and eight backups; page numbers, PDF/HTML previews, notes and the comparison-table export are updated. Source translations and speaker-note IDs remain keyed to the frozen 36-slide source deck; the builder inserts and numbers the overview at export.
