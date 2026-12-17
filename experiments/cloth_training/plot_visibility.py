"""Plot paired AJ contrasts from the archived garment-level predictions."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from cloth_paths import CLOTH_BENCHMARK
import csv

import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE=Path(__file__).resolve().parent
fig,ax=plt.subplots(figsize=(7.8,2.6),layout='constrained')
idx=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
for i,(filename,style,title) in enumerate([('temporal_25600.csv','#176B72','25,600 vs calibrated 0.85'),('temporal_26096.csv','#BF6028','26,096 vs standard 0.60')]):
    with (HERE/'evidence'/filename).open() as f:rows=list(csv.DictReader(f))
    for j,c in enumerate(('uniform','texture')):
        group=sorted((r for r in rows if r['condition']==c),key=lambda r:(r['category'],r['source_group']))
        d=np.array([float(r['diff_AJ']) for r in group]);m=d.mean()
        l,h=np.quantile(d[idx].mean(1),[.025,.975]);y=1-j+(0.12 if i==0 else -0.12)
        ax.errorbar(m,y,xerr=[[m-l],[h-m]],color=style,marker=('o','s')[i],capsize=4,lw=2,label=title if j==0 else None)
ax.axvline(0,color='#667783',ls='--',lw=1);ax.set_xlim(-.06,.9)
ax.set_yticks([0,1],['Textured','Uniform']);ax.set_ylim(-.45,1.45)
ax.set_xlabel('Change in Average Jaccard (percentage points)')
ax.legend(loc='upper center',bbox_to_anchor=(.53,1.33),ncol=2,frameon=False,fontsize=9)
ax.spines[['top','right','left']].set_visible(False);ax.grid(axis='x',alpha=.14)
fig.savefig(HERE/'visibility-transfer.png',dpi=200)
import json
audit=CLOTH_BENCHMARK
queue=audit/'results/vr_fair100_20261028/queue/alltracker'
garment='06060_Tshirt_000781'
fig,axes=plt.subplots(1,2,figsize=(5.2,2.5),layout='constrained')
for c,ax in zip(('uniform','texture'),axes):
    name=c+'_'+garment
    candidates=[json.loads(p.read_text()) for p in queue.glob('*.json') if name in p.name]
    assert len(candidates)==1 and candidates[0]['split']=='evaluation'
    folder=audit/candidates[0]['path']
    rgb=np.load(folder/'rgb.npy',mmap_mode='r');q=json.loads((folder/'queries.json').read_text())
    xy=next(p for p in q if str(p['point_id'])=='1167')
    ax.imshow(rgb[0]);ax.scatter(xy['x'],xy['y'],s=65,edgecolors='white',facecolors='none',linewidths=1.8)
    ax.set_title('Uniform' if c=='uniform' else 'Textured',fontsize=12);ax.axis('off')
fig.savefig(HERE/'paired-appearance.png',dpi=180)

from check_confidence_interaction import summarize
factorial=summarize(HERE/'evidence')
fig,ax=plt.subplots(figsize=(8.1,2.7),layout='constrained')
for i,(data,color,marker,title) in enumerate([
        (factorial['contrasts'],'#176B72','o','Main cohort, 96 garments'),
        (factorial['reserve_contrasts'],'#BF6028','s','Reserve, 24 garments')]):
    for j,method in enumerate(('five_minus_hard_static','five_minus_hard_temporal')):
        d=data[method]
        estimate=d['mean']
        low,high=d['ci95']
        ax.errorbar(estimate,1-j+(.12 if i==0 else -.12),xerr=[[estimate-low],[high-estimate]],
                    color=color,marker=marker,capsize=5,lw=2,label=title if j==0 else None)
ax.set_yticks([0,1],['Two cutoffs','Static cutoff'])
ax.set_ylim(-.43,1.44)
ax.set_xlim(-.2,1.9)
ax.axvline(0,color='#78858D',ls='--',lw=1)
ax.set_xlabel('Five-radius minus four-pixel confidence target (AJ points)')
ax.legend(loc='upper center',bbox_to_anchor=(.50,1.33),ncol=2,frameon=False,fontsize=10)
ax.spines[['top','right','left']].set_visible(False)
ax.grid(axis='x',alpha=.15)
fig.savefig(HERE/'confidence-targets.png',dpi=180)
plt.close(fig)
