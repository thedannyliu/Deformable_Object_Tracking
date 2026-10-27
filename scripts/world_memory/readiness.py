"""Low-resource CPU gate; never occupy a GPU while waiting on prerequisite jobs."""
from pathlib import Path
import time
from .core import ROOT,read_json,write_json,sha256,code_version
from .counterfactual import audit_counterfactual


def await_ready(config_path,output,timeout_seconds=14400):
    config=read_json(config_path);started=time.monotonic();output=Path(output);output.mkdir(parents=True,exist_ok=False)
    checks={
        'rope_physics':ROOT/'results/world_memory/e3/rope_physical_audit/audit.json',
        'counterfactual_physics':ROOT/config['counterfactual_physical_audit'],
        'counterfactual_rope':ROOT/'data/world_memory/counterfactual_v1/worker_rope_0of1.json',
        'counterfactual_rigid':ROOT/'data/world_memory/counterfactual_v1/worker_rigid_0of1.json'}
    for kind,setting in config['cohorts'].items():
        checks[f'{kind}_test_features']=ROOT/setting['reference_features']/f'worker_{kind}_test.json'
        for seed in range(3):
            checks[f'{kind}_train_seed{seed}']=ROOT/setting['training_manifest'].rsplit('/',1)[0]/kind/f'seed{seed}/pair.json'
            if kind=='rope':checks[f'{kind}_development_seed{seed}']=ROOT/setting['development_campaigns'][str(seed)]/f'pair_{kind}_seed{seed}_development.json'
    while True:
        pending=[];hashes={}
        for name,path in checks.items():
            if not path.exists():pending.append(name);continue
            record=read_json(path)
            if record['status'] in ['failed','failed_physical_bounds']:raise RuntimeError(f'Prerequisite failed: {name}')
            if record['status'] not in ['passed','completed']:pending.append(name)
            else:hashes[name]=dict(path=str(path),sha256=sha256(path))
        write_json(output/'status.json',dict(status='waiting' if pending else 'auditing',pending=pending,completed=hashes))
        if not pending:break
        if time.monotonic()-started>timeout_seconds:raise TimeoutError(f'Prerequisites not ready: {pending}')
        print('WAITING',pending,flush=True);time.sleep(30)
    audit_counterfactual(ROOT/config['counterfactual_manifest'],output/'counterfactual_data')
    write_json(output/'status.json',dict(status='passed',completed=hashes,counterfactual_audit_sha256=sha256(output/'counterfactual_data/audit.json'),
               config_sha256=sha256(config_path),elapsed_seconds=time.monotonic()-started,code=code_version()))
