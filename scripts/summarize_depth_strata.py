"""Reaggregate pre-existing depth intervention strata without changing their masks."""
import json
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];DOC=ROOT/'docs/experiments/2026-09-17-review'
old=json.loads((ROOT/'docs/experiments/2026-09-16-phase2/depth_results.json').read_text());rows=[]
for subset in ['depth_boundary','non_boundary']:
    clips=[r for r in old if subset in r['strata']]
    for m in ['bilinear','nearest','boundary_aware','estimated']:
        vals=[r['strata'][subset][m] for r in clips]
        rows.append(dict(subset=subset,method=m,clips=len(vals),samples=sum(r['count'] for r in vals),delta_avg=float(np.mean([r['delta_avg'] for r in vals])),mean_epe3d=float(np.mean([r['epe3d_dataset_units']['mean'] for r in vals]))))
result=dict(definition='GT-visible native-depth 2x2 relative span >5%; original fixed per-point-time masks from phase2; source-macro over clips with that stratum; GT initial query fixed',scope='post hoc summary of pre-existing strata; boundary and non-boundary differ in difficulty, not randomized strata',rows=rows)
(DOC/'depth_strata.json').write_text(json.dumps(result,indent=2));print(json.dumps(result,indent=2))
