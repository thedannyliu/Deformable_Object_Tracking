# World memory execution and experiment coverage

Authorized 2026-10-27. Execution branch: `research/world-memory-20261027`.
The [registered plan](PLAN_zh_TW.md) supplies scientific definitions. This ledger
records actual status; job submission never means scientific completion.

| Experiment | Required outputs | Status |
|---|---|---|
| E0 | Audited replay of PushT/Rope, parity, causality, operation/timing evidence | Completed; see E0_RESULTS.md |
| E1a/E1b | History lengths and matched fixed-slot read interventions | Completed120+36; independently audited; E1_RESULTS.md |
| E2 | Observation injection, object/background controls, output-only invariant | Completed84; full240-branch audit and protocol checks passed; E2_RESULTS.md |
| E3 | Paired physics GT, stable material IDs, clean/occlusion-trained baselines | Primary data/audits and12/12models trained; ropeV1/planar-rigidV3; old rigidV1/V2 rejected; clean-dynamics interpretation gate remains explicit |
| E4 | Frozen probes, action-only/current-image/last-seen/velocity/shuffle controls | Rope3/3 and rigid3/3test cohorts independently recomputed; frozen H1 family negative, see H1_AUDITED_RESULTS_zh_TW.md |
| E5 | Counterfactual histories, swaps, round-trip, anchor rescue |6/6primary model cohorts complete,40pairs/kind with3training seeds; original-plan L18/multi-sampling supplement registered separately; primary cached scores independently recomputed, unsaved bank31/49 not reconstructed |
| E6 | Matched rigid/deformable, memory methods and compute/supervision controls | 18/18trained modules verified,10/18complete test outputs; rigid0FF/GRU all1100cases/group independently recomputed. Other recoveries/CPUaudits live; no complete-cohort improvement claim |

Latest update: E4/E5readback6628592/93 andH1collector6628594 COMPLETED0:0;8,310,048scalarchecks passed. Rigid1FF6628326 andrigid0slots6628182 forecast jobs completed, separateCPUcertifications6629203/6629262. H100GRUstep6626698.4 remainslive withselfquota guard. Batchguard6628361 completed afterallwatchedbatchesbecameterminal; it doesnot covernewjobs. All18fits verified. User validity corrections andmissingnatural/clothpaired/explicitobjectmemory takeprecedence overgridcounts; see RESEARCH_VALIDITY_REVIEW_zh_TW.md.

Historical snapshot checked2026-10-27 13:29 America/New_York. At11:35 scratch reached its300GiB user quota; incomplete E6, monitor6625682, collector6625683 and deferred dispatcher6627269 failed. E4/E5primary outputs remain available. After authorized cache cleanup,10,458cases passed declared artifact hashes; the completed6627977 recovery added98verified cases (10,556/19,800val+test;9,244remaining at that snapshot). Read [storage recovery](STORAGE_RECOVERY_zh_TW.md) for quota measurements, exact cleanup scope and preservation rules. Current bounded recoveries are6628109/6628110/6628181/6628182/6628326/6628327, acrossH200/L40S/H100; they use original frozen numerical code/config/checkpoints. Their planned remaining output reservations leave8.90GiB; emergencyquota guard6628361 watchesonlytheseownrecoverybatches. The original monitor/collector IDs are terminal failures, not live monitors.

Primary jobs remain historically registered in `results/world_memory/primary_jobs_v2.json`; recovery requests are separately preserved in `results/world_memory/storage_recovery_20261027/resumed_jobs.json`.
The collection job promotes results only after completeness and independent
artifact/identity/position checks. [Frozen statistics](STATISTICAL_PROTOCOL.md)
were committed before main held-out scoring. [Rope interim readouts](E4_ROPE_INTERIM.json)
are provisional: last-seen is strong and current probes have not established H1.
The Traditional Chinese [experiment/evidence document](EXPERIMENTS_zh_TW.md) is
the reader-facing account of each design, settings, hypothesis, result and claim.
Validation-only clean-dynamics checks show Rope readouts still lose to simple
motion controls; this limits memory-specific interpretations independently of
whether all formal jobs complete.

Secondary ratio/tracker/transfer/cloth jobs6625846–6625860 were cancelled before
execution after reaching the50-job submission cap. They are **not running or
completed**. Downloaded secondary artifacts passed15source/camera/action checks.
Deferred dispatcher6627269 failed after the quota incident and submitted no
new experiments. Before resubmission the primary independent audit must pass,
and storage reservations must fit. The planned graph contains40supplement/extension experiments plus a
watcher/collector, retaining each accepted job and exact request before proceeding.
These include the added primary trajectory readback plus original-plan L18/multi-noise controls, rigid pose, declared-source
GT/prediction videos, ratio, tracker, released-task sensitivity and cloth. WM→tracker has8conditions×2trackers×20sources=320cases/kind, including output-maskedWM_L0. H100/H200 submissions explicitly useice-gpu. The cloth query metadata was corrected before any formal generation; oldmanifest and allqueryIDs are retained.
Secondary evaluation independently reads saved predictions and recomputes scores;
tracker position never uses predicted visibility as an exclusion mask.

## Original idea coverage

The original idea contains overlapping proposals. The following requirements are
retained explicitly so the main E0–E6 sequence does not silently omit them.

| Proposal in idea | Execution mapping |
|---|---|
| PushT and bimanual rope fixed-action pretrained replay | E0/E1, primary cam1/cam0; second rope camera is a grouped sensitivity control |
| History shortening, corruption, pre-occlusion anchor | E1/E5 |
| Output-only, observation injection, trained physical occlusion | E2/E3/E5; separate temporal protocols |
| Occlusion duration 0/5/10/20/40 and context-boundary tests | E2 pilot 4/9/18, E3–E6 extended 0/5/10/20/40 plus registered boundary values |
| Occlusion ratios 25/50/75/100 percent | Separate20-source/kind P1ratio sweep; actual object-pixel coverage measured independently |
| Static, moving, contact, self-occlusion | E3 motion strata; cloth/self-occlusion extension after rope audit |
| Rigid pose and deformable fixed-material-point GT | E3/E4; no tracker pseudo-GT |
| Latent state probes and action-only/last-seen controls | E4 |
| Same visible observations, distinct hidden states, memory swaps | E5 |
| Recurrent and object-centric memory, matched capacity/compute | E6; method experiments may be negative, not skipped by presuming success |
| Tracker memory and WM→tracker combined pipeline | E6 downstream arm, frozen tracker calibration and causal/offline access labels |
| Cloth-specific simulator/world-model extension | E6 extension; same-renderer feasibility first, alternate engine separately labelled |
| Other released tasks as transfer checks | E6 secondary pretrained task checks after primary sequence |

## Repository and resource policy

Implementation lives in `scripts/world_memory/`; frozen configurations in
`configs/world_memory/`; large artifacts in ignored `data/`, `checkpoints/`,
`results/` and `external/`. Existing research CLIs remain reproducibility APIs.
Use existing idle H200/H100 allocations first; acquire additional Slurm workers
for independent conditions or training seeds after smoke estimates. One process
per GPU; shared checkpoint/dataset downloads are serialized per artifact.
New GPU architectures need their own numerical/operation smoke before pooling
conditions. Paired conditions use the same hardware where practicable.

## Physical-state protocol fixed before test evaluation

The main simulator forecast is initialized from **observed visible RGB history
through frame31**, then runs natively from frame32 without further real RGB
injection. The baseline receives its effective last9 encoded observations;
recurrent methods may process the same earlier observations during burn-in.
This is declared history-conditioned forecasting, distinct from released
single-frame-from-zero replay in E0. It lets the model observe pre-occlusion
motion (including the moving-control impulse at20) instead of being asked to
predict an unobserved random disturbance. Future physical state is never supplied.

Clean/occluded conditions share physics, RGB history through31, robot commands
and source IDs. The sole action difference is the explicitly provided external
occluder schedule bit. Static, moving and contact strata remain separate; moving
and contact are the principal nontrivial state-prediction strata. Physical surface
identity may be unobservable in a short visible prefix; probe calibration and
longer-history/texture controls determine the interpretation of negative results.

Shared AE development checkpoint:500 steps, seed0,64 train sources per kind,
batch8, original IWS CTM autoencoder loss, warm-started from released rope AE.
Validation uses source-disjoint simulator val seeds only. This fixed shared AE
is used across matched dynamics conditions/seeds. Dynamics training uses the
registered600 train sources per kind; held-out test is not used for model choice.

Working commands, failures and job IDs: local `runbook/streams/world_memory_execution.md`.
Durable result tables and source-level denominators will be added here as each
stage passes. Current scientific claims and remaining checks are listed in EXPERIMENTS_zh_TW.md; submitted jobs are never counted as completed experiments.

## 2026-10-27 14:00 update

Matched-device E6 profiles completed on H200 allocation6626706, steps4and5, exit0:0. Pending batches6628192/93 were cancelled beforeexecution, preserving their registration. Samepredeterminedvalidationmovingseed10001/kind, one warmup and3timed fixed-noise repeats/method; allprediction hashes andnative/memoryoperationcounts verified. Results: E6_COST_SUMMARY.csv, E6_COST_PROFILES.json andE6_COST.png. This is one-source engineering evidence, not anaccuracy comparison ormethodspeed significance claim.

Extension code/tests frozen assecondary_dispatch_code_v4 (commit1f8b4be), notsubmitted. Primaryaudit andstorageheadroom remainrequired. Full105passed2skipped. Newcomplete source-level numericalaudits stillpending allprimaryworkers.

## 2026-10-27 training and numeric readback update

All18memoryfits complete2000steps; model/stage/input-recordSHA and64train sources verified. Missingrigid2GRU/slots rantraining-onlysteps6626706.7/.8; rope2slots ran6628821COMPLETED0:0. Training-only phases write noforecasts, preserve2000steps andorderedinputdata; controller/integrationtests passed112with2skipped.

Rigid0FF/GRU recoveryjobs6628109/6628181 complete; separateCPUaudits6628901/6628902 recomputedall1100cases/group/all saved position/visibility/RGBwindows, maximumdelta<3e-17. Rope2GRU6628110COMPLETED0:0; audit6628977running.10/18testoutputgroups complete, notallnumericcohortcertified.

E4/E5kindreadbackjobs6628592/6628593 runfromfrozenfa417dd; collector6628594requiresafterokboth. Theseaudit6600E4val/testcases+480E5paircases perkind; originalH1two-testfamily collectedonlyafterpassed. No E6/H2/H3 completionimplied.
