# Script inventory

Stable script entry points; see [codebase map](../docs/CODEBASE.md) for recommended workflows.

| Script | Purpose |
|---|---|
| [run_late_requery.py](run_late_requery.py) | Privileged fresh frame282 restart, continuous frame120 control, matched24-frame follow-up scoring. |
| [score_followup_review.py](score_followup_review.py) | Score confirmed dense follow-up windows on frozen full-horizon predictions with provenance checks. |
| [build_followup_review.py](build_followup_review.py) | Standalone blind dense wiping follow-up HTML (138–198, 282–306), inherited identity and separate review validation. |
| [event_diagnostics.py](event_diagnostics.py) | Select v0-only event candidates, audit baseline structure, build blind review and validate dense exports. |
| [plot_event_diagnostics.py](plot_event_diagnostics.py) | Post-blind RGB, raw-coordinate and visibility diagnostic panels. |
| [run_event_oracle.py](run_event_oracle.py) | Prepare/execute/score privileged requery only with confirmed material-identity review. |
| [score_event_horizon.py](score_event_horizon.py) | Separate reviewed short-window and exploratory sparse-tail scores; full-clip oracle, fixed-anchor control and displacement strata. |
| [run_event_oracle.sbatch](run_event_oracle.sbatch) | Bounded PACE GPU campaign for reviewed reappearance probes. |
| [init_runbook.py](init_runbook.py) | Initialize local research memory without overwriting notes. |
| [analyze_annotation_events.py](analyze_annotation_events.py) | Sparse annotation state transitions; descriptive, no inferred event timing. |
| [analyze_lifting_coverage.py](analyze_lifting_coverage.py) | Fixed native-depth sampling controls on cached 2D correspondence; no GT tuning. |
| [analyze_progress_review.py](analyze_progress_review.py) | Frozen-result sensitivity and mu0-basis representation diagnostics; no training. |
| [analyze_review_extensions.py](analyze_review_extensions.py) | Common metrics, material/surface error decomposition, and an identity metric control. |
| [audit_dot_cloth.py](audit_dot_cloth.py) | DOT C01 reference-geometry diagnostic, with fixed material-coordinate binding. |
| [audit_dot_phase2.py](audit_dot_phase2.py) | Gate all downloaded cloth scenes before new tracker comparisons. |
| [audit_reference_depth.py](audit_reference_depth.py) | Separate released depth/track disagreement from depth-resampling artifacts. |
| [audit_timestamps.py](audit_timestamps.py) | Compare decoded DROID video length with capture timestamp rows, without guessing alignment. |
| [build_3d_audit_report.py](build_3d_audit_report.py) | Build English results, plots and interactive reference/prediction trajectory views. |
| [build_dino_report.py](build_dino_report.py) | Historical utility; inspect CLI and dated experiment runbook. |
| [build_phd_progress_english.py](build_phd_progress_english.py) | Translate the frozen editable deck, preserve media, and render an English preview. |
| [build_phd_progress_review.py](build_phd_progress_review.py) | Editable Traditional Chinese progress deck and same-layout PDF preview. |
| [build_phd_progress_zh_from_english.py](build_phd_progress_zh_from_english.py) | Translate the latest English deck into Traditional Chinese without changing evidence. |
| [build_reference_pages.py](build_reference_pages.py) | Package a two-step offline annotation UI; no guessed queries or model proposals. |
| [build_results_index.py](build_results_index.py) | Build a local video-first catalog of scored human-reference runs. |
| [build_shareable_presentation.py](build_shareable_presentation.py) | Create small, editable sharing decks; keep original MP4 bytes in a companion ZIP. |
| [build_six_clip_summary.py](build_six_clip_summary.py) | Historical utility; inspect CLI and dated experiment runbook. |
| [build_tracking_presentation.py](build_tracking_presentation.py) | Build an English, editable PowerPoint with all scored overlays embedded. |
| [build_tracking_presentation_v2.py](build_tracking_presentation_v2.py) | Concise English audit deck: 4 core slides, 1 analysis, 10 video slides. |
| [build_tracking_presentation_v3.py](build_tracking_presentation_v3.py) | Concise English audit deck: 4 core slides, 1 analysis, 10 video slides. |
| [compare_models.py](compare_models.py) | Validate paired inputs and aggregate shared, sparse TAP-Vid metrics by video. |
| [compare_reference.py](compare_reference.py) | Render sparse human reference and predictions without interpolating human labels. |
| [depth_interventions.py](depth_interventions.py) | Fixed, nonlearned depth resampling baselines; no trajectory reference is used. |
| [download_aloha.py](download_aloha.py) | Download the small public LeRobot towel release at a pinned revision. |
| [download_droid_subset.py](download_droid_subset.py) | Select raw DROID episodes by language, before seeing tracker output. |
| [download_review_models.py](download_review_models.py) | Historical utility; inspect CLI and dated experiment runbook. |
| [download_robotap_shard.py](download_robotap_shard.py) | Range-fetch only official RoboTAP split0; verify ZIP CRC and uncompressed size. |
| [download_trackdeform_samples.py](download_trackdeform_samples.py) | Download only the three authorized official sample categories, recording hashes. |
| [download_unitree_subset.py](download_unitree_subset.py) | Pinned official Unitree real bimanual towel folding: 4 episodes x 4 cameras. |
| [evaluate_dot_phase2.py](evaluate_dot_phase2.py) | Independent material-coordinate scores; explicit missing-point coverage. |
| [evaluate_l40s_comparison.py](evaluate_l40s_comparison.py) | Score same-device replay and aggregate repeated core throughput. |
| [evaluate_native_depth_baselines.py](evaluate_native_depth_baselines.py) | Evaluator-only strong native-resolution lifting controls on frozen LSFOdyssey tracks. |
| [finalize_3d_audit.py](finalize_3d_audit.py) | Refresh review artifacts from finished jobs, explicitly recording missing outputs. |
| [finalize_phase2.py](finalize_phase2.py) | Evaluate, render and verify the complete phase-two batch; no inference/training. |
| [finalize_progress_review.py](finalize_progress_review.py) | Validate completion and create English result records from numeric artifacts. |
| [finish_dino_audit.py](finish_dino_audit.py) | Separate fixed human probes from automatic tracks; never score different points as GT. |
| [geometry_bridge.py](geometry_bridge.py) | Explicit OpenCV world-to-camera geometry and pixel-center resize transforms. |
| [inspect_data.py](inspect_data.py) | Inspect downloaded sources; no tracker-derived selection or reference. |
| [inspect_unitree.py](inspect_unitree.py) | Historical utility; inspect CLI and dated experiment runbook. |
| [lift_cached_tracks.py](lift_cached_tracks.py) | Lift frozen 2D predictions with cached geometry; no reference used to infer depth. |
| [make_annotation_page.py](make_annotation_page.py) | Standalone, prediction-blind manual annotation page with CSV export. |
| [metrics.py](metrics.py) | Sparse-reference TAP-style metrics. Shapes T,N,2 and T,N. |
| [package_tracking_videos.py](package_tracking_videos.py) | Organize the current six-clip comparison for standalone Google Drive upload. |
| [plot_dot_material_errors.py](plot_dot_material_errors.py) | Post hoc graph-role diagnostic on fixed material references, without inference. |
| [plot_tracking_diagnostics.py](plot_tracking_diagnostics.py) | Sparse error and raw visibility plots; never interpolate reference positions. |
| [prepare_droid.py](prepare_droid.py) | Build full-episode RGB audit inputs, fixed 640x360; preserve every decoded frame. |
| [prepare_l40s_media.py](prepare_l40s_media.py) | Six-method videos with corrected SpatialTracker predictions from the L40S replay. |
| [prepare_reference_pilot.py](prepare_reference_pilot.py) | Prepare user-selected cameras, contiguous native-rate clips, lossless annotation frames. |
| [prepare_review_media.py](prepare_review_media.py) | Render the six evaluated DOT methods and sparse-reference CoW review videos. |
| [prepare_rigid_annotation.py](prepare_rigid_annotation.py) | Prepare three visually screened DROID rigid controls, without tracker-assisted GT. |
| [prepare_youtube_annotation.py](prepare_youtube_annotation.py) | Full YouTube-source videos: native frame sequence, shared 960px RGB inputs and lossless browser assets. |
| [query_timeline.py](query_timeline.py) | Common-query initialization and restoration to the original video timeline. |
| [record_3d_provenance.py](record_3d_provenance.py) | Record available source/input hashes and scheduler states without altering runs. |
| [render_3d_audit_overlays.py](render_3d_audit_overlays.py) | Render saved LSFOdyssey predictions with independent GT; no inference. |
| [render_phase2.py](render_phase2.py) | Review videos and scientific plots from frozen phase-two predictions. |
| [render_sample_comparisons.py](render_sample_comparisons.py) | Render common-node sensor predictions and summarize matched source timestamps. |
| [report_phase2.py](report_phase2.py) | Compact phase-two tables and descriptive paired source-group differences. |
| [resume_depth_phase2.py](resume_depth_phase2.py) | Sanity replay on a replacement GPU after an allocation-level ECC failure. |
| [review_attention.py](review_attention.py) | Exact memory-efficient SDPA backend for V100; no window/attention truncation. |
| [review_cow_stream.py](review_cow_stream.py) | Memory scheduling of the official CoW windowed forward; identical frames/weights. |
| [review_spatial_attention.py](review_spatial_attention.py) | Execute SpatialTrackerV2 attention instead of silently skipping unsupported FP32 Flash. |
| [run_controlled_tapip3d.py](run_controlled_tapip3d.py) | TAPIP3D depth intervention with fixed dataset cameras and one shared input protocol. |
| [run_cotracker.py](run_cotracker.py) | Frozen official CoTracker3 offline inference on a prepared RGB clip. |
| [run_depth_native_init.py](run_depth_native_init.py) | P0 practical control: initialize only from native input depth, not GT 3D tracks. |
| [run_depth_phase2.py](run_depth_phase2.py) | P0: frozen LSFOdyssey clips, shared privileged initialization, no training. |
| [run_dot_phase2_cpu.py](run_dot_phase2_cpu.py) | Prepare gated DOT material references and run official/corner-ablation strides. |
| [run_dot_phase2_gpu.py](run_dot_phase2_gpu.py) | DOT RGB baselines at common graph queries and frozen frame strides. |
| [run_l40s_comparison.py](run_l40s_comparison.py) | Sequential, same-device replay of all six DOT trackers. No training. |
| [run_l40s_spatial_corrected.py](run_l40s_spatial_corrected.py) | Corrected SpatialTracker replay; retain all invalid original outputs for audit. |
| [run_l40s_spatial_rng_replay.py](run_l40s_spatial_rng_replay.py) | Archive the preliminary correction and replay without disturbing support-point RNG. |
| [run_lsfodyssey_pilot.py](run_lsfodyssey_pilot.py) | Frozen 20-sequence LSFOdyssey pilot; subprocesses isolate external model packages. |
| [run_review_batch.py](run_review_batch.py) | Run predeclared additional model inputs; resume only completed outputs. |
| [run_review_edge_ablation.py](run_review_edge_ablation.py) | TrackDeform3D edge-force intervention, identical initialization and other steps. |
| [run_review_tracker.py](run_review_tracker.py) | Additional official trackers, isolated processes, frozen queries and no future GT. |
| [run_rgb_tracker.py](run_rgb_tracker.py) | Official RGB tracking models with identical frozen human query manifests. |
| [run_robotap_pilot.py](run_robotap_pilot.py) | Two-clip evaluator calibration using official human-reviewed RoboTAP tracks. |
| [run_sample_baselines.py](run_sample_baselines.py) | Common-query RGB/3D baselines on official sensor RGB-D samples. |
| [run_tapip3d_geometry.py](run_tapip3d_geometry.py) | Run TAPIP3D on cached VGGT geometry and fixed human queries; no future GT read. |
| [run_trackdeform_audit.py](run_trackdeform_audit.py) | Instrument official drivers without editing upstream tracking code. |
| [run_vggt_geometry.py](run_vggt_geometry.py) | VGGT sparse-global / dense-local geometry cache; explicit paper reconstruction choices. |
| [score_reference.py](score_reference.py) | Score one independently annotated/adjudicated CSV against saved predictions. |
| [select_dino_queries.py](select_dino_queries.py) | Paper-inspired DINOv2 entity sampling with explicit, frozen reconstruction choices. |
| [submit_dino_comparison.py](submit_dino_comparison.py) | Historical utility; inspect CLI and dated experiment runbook. |
| [submit_rigid_comparison.py](submit_rigid_comparison.py) | Register and submit the completed rigid clips, persisting each job immediately. |
| [summarize_3d_diagnostics.py](summarize_3d_diagnostics.py) | Descriptive paired pilot statistics; the source group, not each point, is sampled. |
| [summarize_depth_strata.py](summarize_depth_strata.py) | Reaggregate pre-existing depth intervention strata without changing their masks. |
| [uniform_support_audit.py](uniform_support_audit.py) | Matched 64-query support control; uses no future reference annotations. |
| [validate_annotation_exports.py](validate_annotation_exports.py) | Validate user CSV against its backup and source mapping; recover exact queries if absent. |
| [validate_review_diagnostics.py](validate_review_diagnostics.py) | Numerical checks for new evaluator transformations and spline fitting. |
| [validate_six_clip_results.py](validate_six_clip_results.py) | Validate registered evaluation artifacts, DINO probe identity and video timelines. |
| [run_3d_cpu.sbatch](run_3d_cpu.sbatch) | Slurm submission wrapper (inspect account/partition before use). |
| [run_3d_gpu.sbatch](run_3d_gpu.sbatch) | Slurm submission wrapper (inspect account/partition before use). |
| [run_dino_audit.sbatch](run_dino_audit.sbatch) | Slurm submission wrapper (inspect account/partition before use). |
| [run_pilot.sbatch](run_pilot.sbatch) | Slurm submission wrapper (inspect account/partition before use). |
| [run_reference_pilot.sbatch](run_reference_pilot.sbatch) | Slurm submission wrapper (inspect account/partition before use). |
| [run_rgb_tracker.sbatch](run_rgb_tracker.sbatch) | Slurm submission wrapper (inspect account/partition before use). |
| [run_uniform_support.sbatch](run_uniform_support.sbatch) | Slurm submission wrapper (inspect account/partition before use). |
| [run_vggt_tapip3d.sbatch](run_vggt_tapip3d.sbatch) | Slurm submission wrapper (inspect account/partition before use). |
