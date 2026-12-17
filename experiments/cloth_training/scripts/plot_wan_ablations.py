"""Make report figures from completed ablations, with garment-paired intervals."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path('/storage/ice-shared/cs8803dml/Deformable-Tracking/results/wan_vr_ablations')


def draw(ax, rows, methods, title, xlabel):
    ax.axvline(0, color='#68737c', lw=.85)
    for appearance, color, marker, offset in [('uniform','#276589','o',-.11),('texture','#b7522c','s',.11)]:
        series = [next(r for r in rows if (r['appearance'],r['arm'],r['metric'])==(appearance,key,'AJ'))
                  for key,_ in methods]
        d=np.array([r['difference_pp'] for r in series])
        lo=np.array([r['low'] for r in series])
        hi=np.array([r['high'] for r in series])
        ax.errorbar(d, np.arange(len(d))+offset, xerr=[d-lo,hi-d], fmt=marker,
                    color=color, capsize=3, markersize=5, label=appearance.capitalize())
    ax.set_yticks(np.arange(len(methods)),[label for _,label in methods])
    ax.set_ylim(len(methods)-.5,-.5)
    ax.set_title(title, loc='left', fontweight='bold', fontsize=11)
    ax.set_xlabel(xlabel,fontsize=9)
    ax.grid(axis='x',alpha=.19)
    ax.spines[['top','right']].set_visible(False)


def chart(name, panels):
    fig,axes=plt.subplots(1,2,figsize=(11,3.3),layout='constrained')
    for axis,(folder,methods,title,xlabel) in zip(axes,panels):
        rows=json.loads((ROOT/folder/'summary.json').read_text())
        draw(axis,rows,methods,title,xlabel)
    handles,labels=axes[0].get_legend_handles_labels()
    axes[0].legend(handles,labels,loc='upper center',bbox_to_anchor=(.5,-.25),ncol=2,frameon=False)
    tmp=ROOT/(name+'.tmp.png')
    fig.savefig(tmp,dpi=170)
    tmp.replace(ROOT/(name+'.png'))
    plt.close(fig)



def occlusion_tradeoff():
    with (ROOT/'occlusion_ranking/paired.csv').open() as f:
        ranking=list(csv.DictReader(f))
    precomputed=json.loads((ROOT.parent/'wan_vr_occlusion_trial/score_26096/summary.json').read_text())
    changes=[dict(appearance=r['condition'],arm=r['metric'],metric='AJ',
                  difference_pp=r['weighted_minus_control_pp'],low=r['paired_95_interval_pp'][0],
                  high=r['paired_95_interval_pp'][1]) for r in precomputed]
    for appearance in ('uniform','texture'):
        group=sorted((r for r in ranking if r['condition']==appearance),key=lambda r:(r['category'],r['source_group']))
        indices=(np.arange(4)[None,:,None]*24 + np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        for key in ('AUROC','AP'):
            differences=np.array([float(r['weighted_'+key])-float(r['control_'+key]) for r in group])
            lo,hi=np.quantile(differences[indices].mean(1),[.025,.975])
            changes.append(dict(appearance=appearance,arm=key,metric='AJ',difference_pp=differences.mean(),low=lo,high=hi))
    fig,axes=plt.subplots(1,2,figsize=(10.6,3.1),layout='constrained')
    for ax,methods,title in zip(axes,[[('AJ','Tracking AJ'),('AUROC','Occlusion AUROC'),('AP','Occlusion AP')],
                                      [('false_visible','Occluded → visible'),('missed_visible','Visible → occluded')]],
                                 ['A   Tracking and occlusion ranking','B   Errors at the fixed cutoff of 0.60']):
        draw(ax,changes,methods,title,'Weight 2 minus weight 1 (percentage points)')
    axes[0].legend(loc='upper center',bbox_to_anchor=(.5,-.27),ncol=2,frameon=False)
    fig.savefig(ROOT/'occlusion_weight_effect.png',dpi=170)
    plt.close(fig)


if __name__=='__main__':
    occlusion_tradeoff()
    chart('visibility_ablation',[
        ('visibility_error_oracle',[('correct_false_visible','Correct false-visible'),('correct_missed_visible','Correct missed-visible'),('correct_both','Correct both')],
         'A   Visibility errors corrected using ground truth','AJ change from raw predictions (pp)'),
        ('visibility_evaluation',[('causal_mean3','3-frame mean'),('causal_median3','3-frame median')],
         'B   Causal score smoothing at inference','AJ change from raw predictions (pp)')])
    if all((ROOT/folder/'summary.json').is_file() for folder in ('training_evaluation','matching_evaluation')):
        chart('model_ablation',[
            ('matching_evaluation',[('without_wan_cost','Remove WAN cost'),('without_rgb_cost','Remove RGB cost'),('without_both_costs','Remove both costs')],
             'A   Matching costs at step 25,600','AJ change from both costs enabled (pp)'),
            ('training_evaluation',[('fixed','Freeze Q/K LoRA')],
             'B   VR adaptation from step 496 to 992','AJ change from updating LoRA (pp)')])
