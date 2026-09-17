"""Numerical checks for new evaluator transformations and spline fitting."""
import json
import numpy as np
from analyze_progress_review import fit,to_uvz,to_xyz
from evaluate_dot_phase2 import score
k=np.array([[500.,0,300],[0,500,250],[0,0,1.]])
t=np.linspace(0,1,33);p=np.stack([.4+.03*t,.5-.02*t,np.ones_like(t)],-1)[:,None]
x=to_xyz(p,k,[612,512],200.)
np.testing.assert_allclose(to_uvz(x,k,[612,512],200.),p,atol=1e-12)
np.testing.assert_allclose(fit(x,k,[612,512],200.,4),x,atol=1e-10)
missing=x.copy();missing[0]=np.nan
assert np.isnan(fit(missing,k,[612,512],200.,4)).all()
missing=x.copy();missing[2:5]=np.nan
np.testing.assert_allclose(fit(missing,k,[612,512],200.,4),x,atol=1e-10)
gt=np.zeros((2,4,3));pred=gt.copy();pred[:,3]=np.nan;uv=np.zeros((2,4,2));mask=np.ones((2,4),bool)
r=score(pred,uv,gt,uv,mask,1,[256,256]);assert r['epe_mean']==0 and r['finite_fraction']==.75 and r['relative_pck']['0.02']==.75
rng=np.random.default_rng(0);err=rng.normal(size=(100,3));n=rng.normal(size=(100,3));n/=np.linalg.norm(n,axis=-1,keepdims=True);en=np.sum(err*n,axis=-1);et=err-en[:,None]*n
np.testing.assert_allclose(np.sum(err**2,axis=-1),en**2+np.sum(et**2,axis=-1),atol=1e-12)
print(json.dumps({'coordinate_roundtrip':True,'spline_affine_exact':True,'missing_anchor_rejected':True,'masked_spline_recovers_affine':True,'missing_predictions_fail_pck':True,'orthogonal_error_energy_identity':True},indent=2))
