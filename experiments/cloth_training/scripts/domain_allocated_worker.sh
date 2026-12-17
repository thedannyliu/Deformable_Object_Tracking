#!/bin/bash
set -eu
cd "${CLOTH_EXPERIMENT:-${SLURM_SUBMIT_DIR:-$PWD}}"
export OMP_NUM_THREADS=2 OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
py="${CLOTH_PYTHON:-python3}"
root="${CLOTH_STORAGE:-/storage/ice-shared/cs8803dml/Deformable-Tracking}"
task=$1
# Replay one fixed held-out clip per garment category against the stored parent
# predictions before using another accelerator for either training or evaluation.
"$py" -u - <<'PY'
import json,sys
sys.path.insert(0,'scripts')
from vr_wan_alltracker import *
model,_=load_model('lora')
torch.set_num_threads(2)
seen=set()
for path in sorted(QUEUE.glob('*.json')):
 j=json.loads(path.read_text())
 if j['split']!='evaluation' or j['category'] in seen:continue
 seen.add(j['category'])
 v,q,ids=inputs(j)
 actual=predict(model,v,q)
 with np.load(OUT/'lora'/(j['clip']+'.npz')) as ref:
  drift=np.linalg.norm(actual['tracks']-ref['tracks'],axis=-1)
  print(torch.cuda.get_device_name(),j['clip'],'max and mean displacement difference px',drift.max(),drift.mean(),'visibility disagreements',np.sum(actual['visible']!=ref['visible']),flush=True)
  assert np.isfinite(drift).all() and drift.max()<1
 assert len(seen)<=4
 if len(seen)==4:break
assert len(seen)==4
PY
if [[ $task == vr ]]; then
  while [[ ! -s "$root/data/VR_Folding_train/manifest/train.json" ]]; do sleep 20; done
  /bin/bash scripts/domain_gpu.sbatch train_domain_comparison vr --until 992
else
  while [[ ! -s "$root/results/wan_domain_comparison/kubric/step_992.pt" ]]; do sleep 15; done
fi
exec /bin/bash scripts/domain_gpu.sbatch evaluate_domain_comparison "$task" 992
