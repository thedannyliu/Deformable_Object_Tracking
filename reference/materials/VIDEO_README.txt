# Tracking Audit Videos — Google Drive upload

This folder contains 90 MP4s from the current six-clip audit. Upload this entire folder to Google Drive after extracting the ZIP. Share the folder alongside the lightweight PPT.

## Folder layout

- 01_Deformable/
  - 01_ALOHA_Towel/
  - 02_Shirt_Folding/
  - 03_Table_Wiping/
- 02_Rigid/
  - 01_Yellow_Block/
  - 02_Patterned_Tray/
  - 03_Rubiks_Cube/

Each clip folder contains 15 videos: seven model/settings × two viewing versions, plus one DINO automatic-query overlay.

## Which videos to watch

Start with files containing `GT_Pred__Review_2fps`: these show annotated frames slowly and are the same 42 GT review videos used in the presentation. Green rings are human GT/query points, pink crosses are predicted-visible points, gray crosses are predicted-hidden points. Human GT is never interpolated.

`GT_Pred__Full_Source_*fps` retains the complete frame timeline and the source MP4 playback rate. DROID 60fps is container playback timing; it is not a verified real-time capture clock.

`DINO_Auto...Auto_and_Separate_GT__Review_15fps` shows automatically selected points alongside separate human landmarks. These are DIFFERENT material points; no automatic-point GT accuracy is implied. Colored dots are automatic tracks; green rings show human reference only on annotated frames. Filled auto dots are model-marked moving, not necessarily correct.

## Methods

01 VGGT + TAPIP3D progressive
02 VGGT + TAPIP3D continuous
03 CoTracker3 online
04 BootsTAPIR
05 AllTracker
06 Uniform64 support + VGGT/TAPIP3D progressive (score unchanged human probes)
07 DINO64 support + VGGT/TAPIP3D progressive (score unchanged human probes)
08 DINO automatic-only + VGGT/TAPIP3D progressive (qualitative only)

DINO extraction is a paper-inspired adaptation, not the unreleased official TraceExtract pipeline. Uniform64 and DINO64 are support ablations, not independent tracker architectures.

## Presentation mapping

`S08_01` means slide 8, the leftmost video in the full 23-slide deck; `_02` is the middle and `_03` the right. These IDs appear in the filenames and below the static posters in the lightweight full deck. `PPT_VIDEO_MAP.csv` maps all 48 PPT videos to their descriptive paths. Full-source-rate videos are additional inspection material and have no slide ID.

`VIDEO_INDEX.csv` lists all 90 videos, model names, version, playback rate, source experiment path, paired-reference scores when applicable, sizes and SHA256 checksums. The scores are the same for full and review versions because only playback differs.

No video has been re-encoded or altered. All copied MP4 hashes match the scored source artifacts. Original experiment outputs and the full embedded-video PPT are preserved.

