# English PhD progress deck

English adaptation of the completed Traditional Chinese progress review: 28 core slides and eight backups, with editable text, English speaker notes, source links and two embedded H.264 videos. The first slide is an executive summary, as requested. The user also requested a same-hardware L40S comparison; the frequency plot and throughput table use the separately recorded replay in [the L40S experiment record](../../2026-09-17-l40s/PROTOCOL.md).

`slide_translations.json` maps source text to concise academic English. `speaker_notes.json` preserves metric definitions, mechanisms, negative results, evidence limits and literature sources. `scripts/build_phd_progress_english.py` starts from the frozen source PPTX, preserves its figures/media and numerical tables, reflows English text, replaces the first slide and updates the two hardware-sensitive slides. It refuses a final export without all 72 L40S comparison runs.

Rebuild after the L40S evaluator completes:

```bash
.venv/bin/python scripts/build_phd_progress_english.py
```

Outputs: `results/phd_progress_20260917_english/`, including editable PPTX, PDF layout preview, HTML preview, English notes and a one-page six-method comparison PDF. The PDF is a shared-layout rendering, not a native PowerPoint or LibreOffice export. Native Office font substitution can change layout.
