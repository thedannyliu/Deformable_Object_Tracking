"""Frozen 100-asset extension; stream reference-approved clips without score feedback."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import time
import traceback
from tracking_benchmark.campaigns.vr_fair_prepare import inventory, prepare_one, enqueue, CATEGORIES
from tracking_benchmark.campaigns.vr_fair_worker import ROOT, MODELS, write, sha


def run(root, data, pilot, workers):
    root=root.resolve(); data=data.resolve(); pilot=pilot.resolve()
    root.mkdir(parents=True,exist_ok=True)
    plan=inventory(root,data,25,2,'selection_fair100.json')
    old=json.loads((pilot/'candidate_plan.json').read_text())
    lookup={(r['category'],r['category_rank']):r for r in plan['candidates']}
    for row in old['candidates']:
        assert lookup[row['category'],row['category_rank']]['group']==row['group']
    # Preserve pilot preparation ownership; never concurrently write the same source.
    deadline=time.monotonic()+3600
    while not (pilot/'queue_closed.json').exists():
        if (pilot/'preparation_failure.json').exists():raise RuntimeError('Pilot preparation failed; inspect before extension')
        if time.monotonic()>deadline:raise TimeoutError('Pilot preparation did not close in one hour')
        time.sleep(5)
    old_plan=json.loads((pilot/'frozen_evaluation_plan.json').read_text())
    assert not old_plan['exclusions'], 'Pilot reference exclusions require explicit deterministic reconciliation'
    assets=[dict(lookup[cat,rank],split='development' if rank==0 else 'evaluation')
            for rank in range(25) for cat in CATEGORIES]
    frozen=root/'frozen_evaluation_plan.json'
    if not frozen.exists():
        write(frozen,dict(protocol='vr-fair100-v1',models=MODELS,assets=assets,
              assets_per_category=25,evaluation_assets=96,exclusions=[],frozen_unix=time.time(),
              candidate_plan_sha256=sha(root/'candidate_plan.json'),
              selection_scope='User fixed 100 assets; metadata-only original seeded order; no evaluation outcome selection',
              reference_policy='Every source must pass QC before enqueue; failures stop preparation, no silent replacement'))
    else:
        assert [r['group'] for r in json.loads(frozen.read_text())['assets']]==[r['group'] for r in assets]
    extraction=json.loads((root/'extraction_plan.json').read_text())['candidates']
    candidates={r['group']:r for r in extraction}
    selected=[]; seen=set()
    with ProcessPoolExecutor(max_workers=workers) as pool:
        # Only the requested 100 are prepared; reserves remain unlaunched metadata.
        futures=[pool.submit(prepare_one,candidates[row['group']],str(data)) for row in assets]
        for number,(asset,future) in enumerate(zip(assets,futures)):
            row=future.result()
            if row['status']!='reference_valid':raise RuntimeError(f'Reference failure: {row}')
            if row['canonical_mesh_sha256'] in seen:raise RuntimeError(f'Duplicate canonical geometry: {row["group"]}')
            seen.add(row['canonical_mesh_sha256'])
            row=dict(row,split=asset['split']); selected.append(row)
            enqueue(root,row,row['split'],number)
            write(root/'preparation_progress.json',dict(selected=selected,target=100,updated_unix=time.time()))
            print('QUEUED',number+1,row['group'],row['split'],flush=True)
    write(root/'queue_closed.json',dict(status='all selected jobs queued',assets=100,expected_runs=1200,
                                       created_unix=time.time()))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=Path('results/vr_fair100_20261028'))
    p.add_argument('--data',type=Path,default=Path('data/vr_fair_20261028'))
    p.add_argument('--pilot',type=Path,default=Path('results/vr_fair_20261028'))
    p.add_argument('--workers',type=int,default=4)
    a=p.parse_args()
    try:run(a.root,a.data,a.pilot,a.workers)
    except Exception:
        write(a.root/'preparation_failure.json',dict(traceback=traceback.format_exc(),time=time.time()))
        raise
