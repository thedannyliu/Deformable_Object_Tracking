"""Post hoc graph-role diagnostic on fixed material references, without inference."""
import json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parents[1]


def main():
    out=ROOT/'results/3d_audit/dot/C01'
    data=np.load(out/'tracks_and_reference.npz')
    error=np.linalg.norm(data['coords_world']-data['gt_world'],axis=-1)
    assert error.shape==(120,36)
    corners=[0,5,30,35]
    boundary=[j for j in range(36) if (j//6 in [0,5] or j%6 in [0,5]) and j not in corners]
    groups={'corners':corners,'boundary_without_corners':boundary,'interior':[j for j in range(36) if j not in corners+boundary]}
    summary={name:dict(nodes=ids,mean=float(np.mean(error[1:,ids])),median=float(np.median(error[1:,ids])),p90=float(np.quantile(error[1:,ids],.9))) for name,ids in groups.items()}
    (ROOT/'docs/experiments/2026-09-16/dot_C01_node_roles.json').write_text(json.dumps(summary,indent=2))
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    uv=data['gt_uv'][0];points=axes[0].scatter(uv[:,0],uv[:,1],c=error[1:].mean(0),s=60,cmap='magma')
    for j in corners:axes[0].annotate(str(j),uv[j],xytext=(4,4),textcoords='offset points')
    axes[0].invert_yaxis();axes[0].set_aspect('equal');axes[0].set(title='Mean material error at initial node locations',xlabel='Working-image x (px)',ylabel='Working-image y (px)');fig.colorbar(points,ax=axes[0],label='PLY units')
    for name,ids in groups.items():axes[1].plot(np.arange(2,121),error[1:,ids].mean(1),label=name.replace('_',' '))
    axes[1].set(xlabel='Source frame',ylabel='Mean material EPE (PLY units)',title='Fixed material binding; no future rematching');axes[1].legend(fontsize=8);axes[1].grid(alpha=.25)
    fig.suptitle('DOT C01: one reference-geometry diagnostic; metric scale unverified')
    fig.tight_layout();fig.savefig(out/'material_error_roles.png',dpi=160);plt.close(fig)


if __name__=='__main__':main()
