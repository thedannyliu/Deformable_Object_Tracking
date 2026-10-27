"""Single entrypoint for registered world-memory campaigns."""
import argparse
import json


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    acquisition = commands.add_parser('acquire')
    acquisition.add_argument('--episodes', type=int, default=2)
    acquisition.add_argument('--workers', type=int, default=2)
    prepare = commands.add_parser('prepare')
    prepare.add_argument('--task', choices=['pusht', 'bimanual_rope'], required=True)
    prepare.add_argument('--episode', type=int, required=True)
    replay = commands.add_parser('replay')
    replay.add_argument('--task', choices=['pusht', 'bimanual_rope'], required=True)
    replay.add_argument('--episode', type=int, default=0)
    replay.add_argument('--seed', type=int, default=0)
    replay.add_argument('--steps', type=int, default=64)
    replay.add_argument('--output', required=True)
    replay.add_argument('--history', type=int, default=9)
    replay.add_argument('--no-decode', action='store_true')
    audit = commands.add_parser('audit')
    audit.add_argument('--task', choices=['pusht', 'bimanual_rope'], required=True)
    audit.add_argument('--output', required=True)
    planning=commands.add_parser('plan')
    planning.add_argument('--config',required=True)
    planning.add_argument('--output',required=True)
    campaign=commands.add_parser('campaign')
    campaign.add_argument('--manifest',required=True)
    campaign.add_argument('--task',choices=['pusht','bimanual_rope'],required=True)
    campaign.add_argument('--stages',nargs='+',choices=['E1a','E1b','E2'],required=True)
    campaign.add_argument('--shard',type=int,default=0)
    campaign.add_argument('--shards',type=int,default=1)
    simulation=commands.add_parser('sim-pilot')
    simulation.add_argument('--output',required=True)
    reporting=commands.add_parser('report')
    reporting.add_argument('--campaign',required=True)
    reporting.add_argument('--output',required=True)
    reporting.add_argument('--stages',nargs='+',choices=['E1a','E1b','E2'])
    simplan=commands.add_parser('sim-plan')
    simplan.add_argument('--config',required=True)
    simplan.add_argument('--output',required=True)
    simdata=commands.add_parser('sim-generate')
    simdata.add_argument('--manifest',required=True)
    simdata.add_argument('--kind',choices=['rigid','rope'],required=True)
    simdata.add_argument('--shard',type=int,default=0)
    simdata.add_argument('--shards',type=int,default=1)
    training=commands.add_parser('train')
    training.add_argument('--manifest',required=True)
    training.add_argument('--output',required=True)
    training.add_argument('--stage',type=int,choices=[1,2],required=True)
    training.add_argument('--kind',choices=['rigid','rope','both'],required=True)
    training.add_argument('--condition',choices=['clean','occlusion'],required=True)
    training.add_argument('--seed',type=int,default=0)
    training.add_argument('--steps',type=int,required=True)
    training.add_argument('--batch-size',type=int,default=8)
    training.add_argument('--source-limit',type=int)
    training.add_argument('--ae-checkpoint')
    training.add_argument('--dynamics-checkpoint')
    training.add_argument('--decoder-only',action='store_true')
    training.add_argument('--precision',choices=['32-true','bf16-mixed'],default='32-true')
    training.add_argument('--attention-backend',choices=['math','auto'],default='math')
    protocols=commands.add_parser('protocol-audit')
    protocols.add_argument('--task',choices=['pusht','bimanual_rope'],required=True)
    protocols.add_argument('--output',required=True)
    aecheck=commands.add_parser('ae-check')
    aecheck.add_argument('--manifest',required=True)
    aecheck.add_argument('--output',required=True)
    aecheck.add_argument('--checkpoint')
    aecheck.add_argument('--source-limit',type=int,default=4)
    plotting=commands.add_parser('plot-diagnostics')
    plotting.add_argument('--evidence',required=True)
    simaudit=commands.add_parser('sim-audit')
    simaudit.add_argument('--manifest',required=True)
    simaudit.add_argument('--output',required=True)
    precisionaudit=commands.add_parser('precision-audit')
    precisionaudit.add_argument('--manifest',required=True)
    precisionaudit.add_argument('--checkpoint',required=True)
    precisionaudit.add_argument('--output',required=True)
    trainplan=commands.add_parser('train-plan')
    trainplan.add_argument('--config',required=True)
    trainplan.add_argument('--output',required=True)
    trainpair=commands.add_parser('train-pair')
    trainpair.add_argument('--manifest',required=True)
    trainpair.add_argument('--kind',choices=['rigid','rope','cloth'],required=True)
    trainpair.add_argument('--seed',type=int,choices=[0,1,2],required=True)
    encparity=commands.add_parser('encoder-parity')
    encparity.add_argument('--checkpoint',required=True)
    encparity.add_argument('--output',required=True)
    reference=commands.add_parser('encode-reference')
    reference.add_argument('--manifest',required=True)
    reference.add_argument('--checkpoint',required=True)
    reference.add_argument('--output',required=True)
    reference.add_argument('--kind',choices=['rigid','rope'],required=True)
    reference.add_argument('--splits',nargs='+',choices=['train','val','test'],required=True)
    reference.add_argument('--lengths',nargs='+',type=int,default=[0,18])
    forecasts=commands.add_parser('cache-forecasts')
    forecasts.add_argument('--manifest',required=True)
    forecasts.add_argument('--checkpoint',required=True)
    forecasts.add_argument('--output',required=True)
    forecasts.add_argument('--kind',choices=['rigid','rope'],required=True)
    forecasts.add_argument('--condition',choices=['clean','occlusion'],required=True)
    forecasts.add_argument('--training-seed',type=int,required=True)
    forecasts.add_argument('--splits',nargs='+',choices=['train','val','test'],required=True)
    forecasts.add_argument('--lengths',nargs='+',type=int,default=[0,18])
    forecasts.add_argument('--source-limit',type=int)
    forecasts.add_argument('--sampling-seed',type=int,default=0)
    probes=commands.add_parser('fit-probes')
    probes.add_argument('--reference',required=True)
    probes.add_argument('--kind',choices=['rigid','rope'],required=True)
    probes.add_argument('--output',required=True)
    probes.add_argument('--steps',type=int,default=2000)
    simforecast=commands.add_parser('forecast-pair')
    simforecast.add_argument('--training-manifest',required=True)
    simforecast.add_argument('--manifest',required=True)
    simforecast.add_argument('--output',required=True)
    simforecast.add_argument('--kind',choices=['rigid','rope'],required=True)
    simforecast.add_argument('--seed',type=int,choices=[0,1,2],required=True)
    simforecast.add_argument('--phase',choices=['development','test'],required=True)
    stateeval=commands.add_parser('evaluate-states')
    stateeval.add_argument('--campaign',required=True)
    stateeval.add_argument('--reference',required=True)
    stateeval.add_argument('--probes',required=True)
    stateeval.add_argument('--output',required=True)
    stateeval.add_argument('--kind',choices=['rigid','rope'],required=True)
    stateeval.add_argument('--split',choices=['val','test'],required=True)
    stateeval.add_argument('--seeds',nargs='+',type=int,required=True)
    cfplan=commands.add_parser('counterfactual-plan')
    cfplan.add_argument('--config',required=True)
    cfplan.add_argument('--output',required=True)
    cf=commands.add_parser('counterfactual')
    cf.add_argument('--manifest',required=True)
    cf.add_argument('--checkpoint',required=True)
    cf.add_argument('--probes',required=True)
    cf.add_argument('--output',required=True)
    cf.add_argument('--kind',choices=['rigid','rope'],required=True)
    cf.add_argument('--condition',choices=['clean','occlusion'],required=True)
    cf.add_argument('--training-seed',type=int,required=True)
    cf.add_argument('--length',type=int,choices=[0,18,40],default=40)
    cf.add_argument('--sampling-seed',type=int,default=0)
    memaudit=commands.add_parser('memory-audit')
    memaudit.add_argument('--output',required=True)
    memtrain=commands.add_parser('fit-memory')
    memtrain.add_argument('--campaign',required=True)
    memtrain.add_argument('--reference',required=True)
    memtrain.add_argument('--kind',choices=['rigid','rope'],required=True)
    memtrain.add_argument('--seed',type=int,required=True)
    memtrain.add_argument('--method',choices=['ff','gru','slots'],required=True)
    memtrain.add_argument('--output',required=True)
    memtrain.add_argument('--steps',type=int,default=2000)
    memtrain.add_argument('--source-limit',type=int,default=64)
    memtrain.add_argument('--baseline-condition',choices=['clean','occlusion'],default='occlusion')
    memeval=commands.add_parser('evaluate-memory')
    memeval.add_argument('--manifest',required=True)
    memeval.add_argument('--checkpoint',required=True)
    memeval.add_argument('--memory-checkpoint',required=True)
    memeval.add_argument('--output',required=True)
    memeval.add_argument('--kind',choices=['rigid','rope'],required=True)
    memeval.add_argument('--seed',type=int,required=True)
    memeval.add_argument('--split',choices=['val','test'],required=True)
    memeval.add_argument('--lengths',nargs='+',type=int,required=True)
    memeval.add_argument('--source-limit',type=int)
    physical=commands.add_parser('physics-preflight')
    physical.add_argument('--manifest',required=True)
    physical.add_argument('--output',required=True)
    pipeline=commands.add_parser('formal-pair')
    pipeline.add_argument('--config',required=True)
    pipeline.add_argument('--kind',choices=['rigid','rope','cloth'],required=True)
    pipeline.add_argument('--seed',type=int,choices=[0,1,2],required=True)
    pipeline.add_argument('--phase',choices=['all','E4-development','E4-test','E5','E6-ff','E6-gru','E6-slots','E6-train-ff','E6-train-gru','E6-train-slots'],default='all')
    ready=commands.add_parser('await-ready')
    ready.add_argument('--config',required=True)
    ready.add_argument('--output',required=True)
    generated=commands.add_parser('fit-generated-probes')
    generated.add_argument('--campaign',required=True)
    generated.add_argument('--reference',required=True)
    generated.add_argument('--kind',choices=['rigid','rope'],required=True)
    generated.add_argument('--seed',type=int,required=True)
    generated.add_argument('--condition',choices=['clean','occlusion'],required=True)
    generated.add_argument('--output',required=True)
    generated.add_argument('--steps',type=int,default=2000)
    final=commands.add_parser('final-report')
    final.add_argument('--config',required=True)
    final.add_argument('--output',required=True)
    collect=commands.add_parser('collect-primary')
    collect.add_argument('--config',required=True)
    collect.add_argument('--output',required=True)
    collect.add_argument('--promote',action='store_true')
    watch=commands.add_parser('watch-jobs')
    watch.add_argument('--registry',required=True)
    watch.add_argument('--output',required=True)
    transferacquire=commands.add_parser('acquire-transfer')
    transferacquire.add_argument('--output',required=True)
    transfer=commands.add_parser('transfer')
    transfer.add_argument('--model',choices=['bimanual_rope_cam1','single_grasp_cam0','bimanual_sweep_cam0'],required=True)
    transfer.add_argument('--output',required=True)
    ratios=commands.add_parser('ratio-experiment')
    ratios.add_argument('--config',required=True)
    ratios.add_argument('--output',required=True)
    ratios.add_argument('--kind',choices=['rigid','rope'],required=True)
    tracking=commands.add_parser('tracker-pipeline')
    tracking.add_argument('--config',required=True)
    tracking.add_argument('--output',required=True)
    tracking.add_argument('--kind',choices=['rigid','rope'],required=True)
    clothplan=commands.add_parser('cloth-plan')
    clothplan.add_argument('--config',required=True)
    clothplan.add_argument('--output',required=True)
    clothdata=commands.add_parser('cloth-generate')
    clothdata.add_argument('--manifest',required=True)
    clothdata.add_argument('--shard',type=int,default=0)
    clothdata.add_argument('--shards',type=int,default=1)
    clothae=commands.add_parser('cloth-prepare-ae')
    clothae.add_argument('--config',required=True)
    clothfeatures=commands.add_parser('cloth-prepare-features')
    clothfeatures.add_argument('--config',required=True)
    clothcollect=commands.add_parser('collect-cloth')
    clothcollect.add_argument('--config',required=True)
    clothcollect.add_argument('--output',required=True)
    secondarysubmit=commands.add_parser('submit-secondary')
    secondarysubmit.add_argument('--primary-config',required=True)
    secondarysubmit.add_argument('--output',required=True)
    secondarycollect=commands.add_parser('collect-secondary')
    secondarycollect.add_argument('--primary-config',required=True)
    secondarycollect.add_argument('--cloth-config',required=True)
    secondarycollect.add_argument('--output',required=True)
    secondarycollect.add_argument('--promote',action='store_true')
    cfsupplement=commands.add_parser('counterfactual-supplement')
    cfsupplement.add_argument('--config',required=True)
    cfsupplement.add_argument('--output',required=True)
    cfsupplement.add_argument('--kind',choices=['rigid','rope'],required=True)
    cfsupplement.add_argument('--training-seed',type=int,choices=[0,1,2],required=True)
    pose=commands.add_parser('rigid-pose')
    pose.add_argument('--config',required=True)
    pose.add_argument('--output',required=True)
    review=commands.add_parser('visual-review')
    review.add_argument('--config',required=True)
    review.add_argument('--output',required=True)
    explanatory=commands.add_parser('explanatory-videos')
    explanatory.add_argument('--config',required=True)
    explanatory.add_argument('--output',required=True)
    explanatory.add_argument('--ffmpeg',required=True)
    costs=commands.add_parser('profile-cost')
    costs.add_argument('--config',required=True)
    costs.add_argument('--output',required=True)
    costs.add_argument('--kind',choices=['rigid','rope'],required=True)
    trajectories=commands.add_parser('trajectory-metrics')
    trajectories.add_argument('--config',required=True)
    trajectories.add_argument('--output',required=True)
    readouts=commands.add_parser('audit-readouts')
    readouts.add_argument('--config',required=True)
    readouts.add_argument('--output',required=True)
    readouts.add_argument('--kind',choices=['rigid','rope'],required=True)
    readouts.add_argument('--phase',choices=['E4','E5','both'],default='both')
    collect_readouts=commands.add_parser('collect-readout-audits')
    collect_readouts.add_argument('--config',required=True)
    collect_readouts.add_argument('--audit-root',required=True)
    collect_readouts.add_argument('--output',required=True)
    foundation=commands.add_parser('foundation-check')
    foundation.add_argument('--config',required=True)
    foundation.add_argument('--output',required=True)
    foundation.add_argument('--kind',choices=['rigid','rope'],required=True)
    foundation.add_argument('--ffmpeg',required=True)
    natural=commands.add_parser('natural-pilot')
    natural.add_argument('--output',required=True)
    natural.add_argument('--config')
    natural.add_argument('--shard',type=int,default=0)
    natural.add_argument('--shards',type=int,default=1)
    natural_render=commands.add_parser('natural-render')
    natural_render.add_argument('--input',required=True)
    natural_render.add_argument('--output',required=True)
    natural_render.add_argument('--ffmpeg',required=True)
    matched_cloth=commands.add_parser('matched-cloth-pilot')
    matched_cloth.add_argument('--config',required=True)
    matched_cloth.add_argument('--output',required=True)
    natural_audit=commands.add_parser('natural-audit')
    natural_audit.add_argument('--input',required=True)
    natural_audit.add_argument('--output',required=True)
    natural_codec=commands.add_parser('natural-codec-check')
    natural_codec.add_argument('--config',required=True)
    natural_codec.add_argument('--output',required=True)
    natural_codec.add_argument('--ffmpeg',required=True)
    matched_render=commands.add_parser('matched-cloth-render')
    matched_render.add_argument('--input',required=True)
    matched_render.add_argument('--output',required=True)
    matched_render.add_argument('--ffmpeg',required=True)
    natural_export=commands.add_parser('natural-training-export')
    natural_export.add_argument('--input',required=True)
    natural_export.add_argument('--output',required=True)
    natural_export.add_argument('--split',choices=['train','val'],required=True)
    natural_combine=commands.add_parser('natural-training-combine')
    natural_combine.add_argument('--config',required=True)
    natural_combine.add_argument('--output',required=True)
    args = parser.parse_args()
    if args.command == 'acquire':
        from .acquire import acquire
        records = acquire(args.episodes, args.workers)
        print(json.dumps({'status': 'completed', 'artifacts': len(records)}))
    elif args.command == 'prepare':
        from .data import prepare_episode
        print(prepare_episode(args.task, args.episode))
    elif args.command == 'replay':
        from .rollout import replay
        replay(args)
    elif args.command == 'audit':
        from .rollout import audit
        audit(args)
    elif args.command=='plan':
        from .campaign import plan
        plan(args.config,args.output)
    elif args.command=='campaign':
        from .campaign import execute
        execute(args.manifest,args.task,args.stages,args.shard,args.shards)
    elif args.command=='sim-pilot':
        from .sim import pilot
        pilot(args.output)
    elif args.command=='report':
        from .report import report
        report(args.campaign,args.output,args.stages)
    elif args.command=='sim-plan':
        from .sim import dataset_plan
        dataset_plan(args.config,args.output)
    elif args.command=='sim-generate':
        from .sim import dataset_generate
        dataset_generate(args.manifest,args.kind,args.shard,args.shards)
    elif args.command=='train':
        from .training import train
        train(args.manifest,args.output,stage=args.stage,kind=args.kind,condition=args.condition,
              seed=args.seed,steps=args.steps,batch_size=args.batch_size,source_limit=args.source_limit,
              ae_checkpoint=args.ae_checkpoint,precision=args.precision,attention_backend=args.attention_backend,
              dynamics_checkpoint=args.dynamics_checkpoint,decoder_only=args.decoder_only)
    elif args.command=='protocol-audit':
        from .protocol_audit import protocol_audit
        protocol_audit(args.task,args.output)
    elif args.command=='ae-check':
        from .sim_evaluate import ae_check
        ae_check(args.manifest,args.output,args.checkpoint,args.source_limit)
    elif args.command=='plot-diagnostics':
        from .report import plot_diagnostics
        plot_diagnostics(args.evidence)
    elif args.command=='sim-audit':
        from .sim_audit import audit_sim
        audit_sim(args.manifest,args.output)
    elif args.command=='precision-audit':
        from .precision_audit import precision_audit
        precision_audit(args.manifest,args.checkpoint,args.output)
    elif args.command=='train-plan':
        from .training_campaign import plan_training
        plan_training(args.config,args.output)
    elif args.command=='train-pair':
        from .training_campaign import train_pair
        train_pair(args.manifest,args.kind,args.seed)
    elif args.command=='encoder-parity':
        from .features import encoder_parity
        encoder_parity(args.checkpoint,args.output)
    elif args.command=='encode-reference':
        from .features import encode_reference
        encode_reference(args.manifest,args.checkpoint,args.output,args.kind,args.splits,args.lengths)
    elif args.command=='cache-forecasts':
        from .forecast import cache_forecasts
        cache_forecasts(args.manifest,args.checkpoint,args.output,args.kind,args.condition,args.training_seed,
                        args.splits,args.lengths,args.source_limit,args.sampling_seed)
    elif args.command=='fit-probes':
        from .probes import fit_probes
        fit_probes(args.reference,args.kind,args.output,args.steps)
    elif args.command=='forecast-pair':
        from .sim_campaign import forecast_pair
        forecast_pair(args.training_manifest,args.manifest,args.output,args.kind,args.seed,args.phase)
    elif args.command=='evaluate-states':
        from .state_evaluate import evaluate_states
        evaluate_states(args.campaign,args.reference,args.probes,args.output,args.kind,args.split,args.seeds)
    elif args.command=='counterfactual-plan':
        from .counterfactual import plan_counterfactual
        plan_counterfactual(args.config,args.output)
    elif args.command=='counterfactual':
        from .counterfactual import run_counterfactual
        run_counterfactual(args.manifest,args.checkpoint,args.probes,args.output,args.kind,args.condition,args.training_seed,args.length,sampling_seed=args.sampling_seed)
    elif args.command=='memory-audit':
        from .memory import architecture_audit
        architecture_audit(args.output)
    elif args.command=='fit-memory':
        from .memory import fit_memory
        fit_memory(args.campaign,args.reference,args.kind,args.seed,args.method,args.output,args.steps,args.source_limit,args.baseline_condition)
    elif args.command=='evaluate-memory':
        from .memory_evaluate import evaluate_memory
        evaluate_memory(args.manifest,args.checkpoint,args.memory_checkpoint,args.output,args.kind,args.seed,args.split,args.lengths,args.source_limit)
    elif args.command=='physics-preflight':
        from .physics_preflight import physics_preflight
        physics_preflight(args.manifest,args.output)
    elif args.command=='formal-pair':
        from .pipeline import formal_pair
        formal_pair(args.config,args.kind,args.seed,args.phase)
    elif args.command=='await-ready':
        from .readiness import await_ready
        await_ready(args.config,args.output)
    elif args.command=='fit-generated-probes':
        from .generated_probes import fit_generated_probes
        fit_generated_probes(args.campaign,args.reference,args.kind,args.seed,args.condition,args.output,args.steps)
    elif args.command=='final-report':
        from .final_report import final_report
        final_report(args.config,args.output)
    elif args.command=='collect-primary':
        from .cohort_audit import collect_primary
        collect_primary(args.config,args.output,args.promote)
    elif args.command=='watch-jobs':
        from .job_watch import watch_jobs
        watch_jobs(args.registry,args.output)
    elif args.command=='acquire-transfer':
        from .transfer import acquire_transfer
        acquire_transfer(args.output)
    elif args.command=='transfer':
        from .transfer import run_transfer
        run_transfer(args.model,args.output)
    elif args.command=='ratio-experiment':
        from .secondary import ratio_experiment
        ratio_experiment(args.config,args.output,args.kind)
    elif args.command=='tracker-pipeline':
        from .secondary import tracker_pipeline
        tracker_pipeline(args.config,args.output,args.kind)
    elif args.command=='cloth-plan':
        from .cloth import plan_dataset
        plan_dataset(args.config,args.output)
    elif args.command=='cloth-generate':
        from .cloth import generate_dataset
        generate_dataset(args.manifest,args.shard,args.shards)
    elif args.command=='cloth-prepare-ae':
        from .cloth_campaign import prepare_ae
        prepare_ae(args.config)
    elif args.command=='cloth-prepare-features':
        from .cloth_campaign import prepare_features
        prepare_features(args.config)
    elif args.command=='collect-cloth':
        from .cloth_campaign import collect_cloth
        collect_cloth(args.config,args.output)
    elif args.command=='submit-secondary':
        from .submission import submit_secondary
        submit_secondary(args.primary_config,args.output)
    elif args.command=='collect-secondary':
        from .secondary_report import collect_secondary
        collect_secondary(args.primary_config,args.cloth_config,args.output,args.promote)
    elif args.command=='counterfactual-supplement':
        from .counterfactual_supplement import supplement
        supplement(args.config,args.output,args.kind,args.training_seed)
    elif args.command=='rigid-pose':
        from .rigid_pose import evaluate_rigid_pose
        evaluate_rigid_pose(args.config,args.output)
    elif args.command=='visual-review':
        from .visual_review import make_review
        make_review(args.config,args.output)
    elif args.command=='explanatory-videos':
        from .visual_review import make_explanatory_videos
        make_explanatory_videos(args.config,args.output,args.ffmpeg)
    elif args.command=='profile-cost':
        from .cost_profile import profile
        profile(args.config,args.output,args.kind)
    elif args.command=='trajectory-metrics':
        from .physical_metrics import evaluate_trajectories
        evaluate_trajectories(args.config,args.output)
    elif args.command=='audit-readouts':
        from .readout_audit import audit_readouts
        audit_readouts(args.config,args.output,args.kind,args.phase)
    elif args.command=='collect-readout-audits':
        from .readout_audit import collect_readout_audits
        collect_readout_audits(args.config,args.audit_root,args.output)
    elif args.command=='foundation-check':
        from .foundation import diagnose
        diagnose(args.config,args.output,args.kind,args.ffmpeg)
    elif args.command=='natural-pilot':
        from .natural import pilot
        pilot(args.output,args.config,args.shard,args.shards)
    elif args.command=='natural-render':
        from .natural_render import render_pilot
        render_pilot(args.input,args.output,args.ffmpeg)
    elif args.command=='matched-cloth-pilot':
        from .cloth_counterfactual import pilot
        pilot(args.config,args.output)
    elif args.command=='natural-audit':
        from .natural_audit import audit
        audit(args.input,args.output)
    elif args.command=='natural-codec-check':
        from .natural_codec import check
        check(args.config,args.output,args.ffmpeg)
    elif args.command=='matched-cloth-render':
        from .cloth_counterfactual_render import render
        render(args.input,args.output,args.ffmpeg)
    elif args.command=='natural-training-export':
        from .natural_training_data import export
        export(args.input,args.output,args.split)
    elif args.command=='natural-training-combine':
        from .natural_training_data import combine
        combine(args.config,args.output)


if __name__ == '__main__':
    main()
