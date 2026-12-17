"""Generate report figures from the existing held-out trajectories and milestone scores."""
from cloth_paths import CLOTH_REPOSITORY
import csv
import json
from pathlib import Path
import sys

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

from summarize_vr_ditracker import AUDIT, FROZEN, OUT as RELEASE

from tracking_benchmark.evaluation.vr_official_metrics import score

RUNS = RELEASE.parent/'wan_domain_comparison'
FINAL = RUNS/'score_25600'
DEST = FINAL/'final_report'
BLUE, ORANGE = '#176a9b','#c36524'


def learning_curves():
    milestones=[json.loads((RUNS/p/'comparison.json').read_text()) for p in
                ('score_992','score_kubric_4526_vr_5952','score_kubric_10602_vr_16616','score_25600')]
    fig,axes=plt.subplots(1,2,figsize=(9.4,3.8),sharey=True,constrained_layout=True)
    for ax,cond in zip(axes,('uniform','texture')):
        first=milestones[0]['summary'][cond]['scores_percent']
        for name,label,color,marker in [('vr','VR-Folding',BLUE,'o'),('kubric','Kubric',ORANGE,'s')]:
            steps=[496]+[m['steps'][name] if 'steps' in m else m['step'] for m in milestones]
            values=[first['lora']['AJ']]+[m['summary'][cond]['scores_percent'][name]['AJ'] for m in milestones]
            ax.plot(steps,values,label=label,marker=marker,color=color,linewidth=2)
        ax.axhline(first['DiTracker']['AJ'],color='#4e5259',ls='--',label='Released DiTracker')
        ax.set(title=('Uniform' if cond=='uniform' else 'Textured')+' garments',xlabel='Optimizer updates (thousands)',xticks=[0,5000,10000,15000,20000,25000],ylim=(20,54))
        ax.set_xticklabels(['0','5','10','15','20','25'])
        ax.spines[['right','top']].set_visible(False)
        ax.grid(axis='y',alpha=.2)
    axes[0].set_ylabel('Average Jaccard (%)')
    axes[0].legend(frameon=False,loc='lower right',fontsize=8)
    fig.savefig(DEST/'aj_learning_curves.png',dpi=220)
    plt.close(fig)


def diagnose():
    refs={r['clip']:r for r in csv.DictReader((FINAL/'paired_scores.csv').open())}
    rows=[]; examples=[]
    for p in sorted((FROZEN/'queue/alltracker').glob('*.json')):
        item=json.loads(p.read_text())
        if item['split']!='evaluation':continue
        clip=item['clip']; folder=AUDIT/item['path']
        with np.load(FINAL/'vr'/(clip+'.npz')) as local,np.load(RELEASE/(clip+'.npz')) as released,np.load(folder/'gt.npz') as gt:
            np.testing.assert_array_equal(local['point_ids'],released['point_ids'])
            np.testing.assert_array_equal(local['point_ids'],gt['point_ids'])
            np.testing.assert_allclose(local['queries'],released['queries'],atol=1e-4,rtol=0)
            row={k:item[k] for k in ('clip','source_group','category','condition')}
            for a,positions in [('local',local),('open',released)]:
                for b,vis in [('local',local),('open',released)]:
                    pred=dict(tracks=positions['tracks'],visible=vis['visible'])
                    row[a+'_'+b]=100*score(gt,pred,local['queries'],(256,256))['average_jaccard']
            for col,orig in [('local_local','vr_AJ'),('open_open','DiTracker_AJ')]:
                assert abs(row[col]-100*float(refs[clip][orig]))<1e-7
            # Keep the operating threshold and positions fixed, drop only the confidence multiplier.
            unweighted=local['visibility_and_confidence'][...,0]>=.6
            alternative=score(gt,dict(tracks=local['tracks'],visible=unweighted),local['queries'],(256,256))
            row['visibility_only_aj']=100*alternative['average_jaccard']
            row['visibility_only_oa']=100*alternative['occlusion_accuracy']
            v=gt['visible'].astype(bool); known=gt['visibility_labeled'].astype(bool)
            # First three continuously labeled visible frames after a labeled occlusion.
            # The initial visible run does not count as a reappearance.
            recent=np.zeros_like(v)
            visible=known & v
            transitions=visible[1:] & known[:-1] & ~v[:-1]
            for offset in range(1,4):
                if offset>1:
                    transitions=transitions[:-1] & visible[offset:]
                recent[offset:] |= transitions
            for tag,mask,target in [('visible_missed',visible,False),('hidden_reported_visible',known & ~v,True),('reappearance_missed',recent,False)]:
                mask=mask.copy()
                mask[0]=False
                row[tag+'_count']=int(mask.sum())
                for name,pred in [('local',local),('open',released)]:
                    row[name+'_'+tag]=int(np.sum(mask & (pred['visible']==target)))
            rows.append(row)
            # Illustrate the common false-visible error after a point is covered by a fold.
            wrong=known & ~v & local['visible'] & ~released['visible']
            for t,j in zip(*np.where(wrong)):
                before=np.flatnonzero(visible[:t,j] & gt['position_labeled'][:t,j] & local['visible'][:t,j] & released['visible'][:t,j])
                if not len(before) or before[-1]==0 or t<3:continue
                last=int(before[-1])
                if np.linalg.norm(local['tracks'][last,j]-gt['tracks'][last,j])>=4:continue
                examples.append((row['local_open']-row['local_local'],clip,folder,t,j,last))
                break
    assert len(rows)==192 and len({r['source_group'] for r in rows})==96
    with (DEST/'visibility_swap.csv').open('w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    fig,ax=plt.subplots(figsize=(8.4,3.55),constrained_layout=True)
    positions=np.arange(4)
    for c,label,offset,color in [('uniform','Uniform',-.18,BLUE),('texture','Textured',.18,ORANGE)]:
        group=[r for r in rows if r['condition']==c]
        scores=[np.mean([r[tag] for r in group]) for tag in ('local_local','open_local','local_open','open_open')]
        bars=ax.bar(positions+offset,scores,width=.34,color=color,label=label)
        ax.bar_label(bars,fmt='%.1f',padding=2,fontsize=9)
    ax.set(ylim=(0,59),ylabel='Average Jaccard (%)',xticks=positions)
    ax.set_xticklabels(['Local coordinates\nLocal visibility','Released coordinates\nLocal visibility',
                        'Local coordinates\nReleased visibility','Released coordinates\nReleased visibility'])
    ax.legend(frameon=False,loc='upper left',ncol=2)
    ax.spines[['right','top']].set_visible(False)
    fig.savefig(DEST/'visibility_swap.png',dpi=220)
    plt.close(fig)
    ranked=sorted(examples,key=lambda e:(e[0],e[1]))
    if ranked:
        _,clip,folder,t,j,last=ranked[len(ranked)//2]
        rgb=np.load(folder/'rgb.npy',mmap_mode='r')
        with np.load(FINAL/'vr'/(clip+'.npz')) as local,np.load(RELEASE/(clip+'.npz')) as released,np.load(folder/'gt.npz') as gt:
            fig,axes=plt.subplots(1,3,figsize=(9.5,3.4),constrained_layout=True)
            for ax,k,title in zip(axes,[0,last,t],['Query','Before occlusion','Labeled occluded']):
                ax.imshow(rgb[k]); ax.axis('off'); ax.set_title(f'{title} · frame {k}',fontsize=10)
                if gt['visible'][k,j]:
                    ax.plot(*gt['tracks'][k,j],marker='o',mfc='none',mec='white',mew=1.8,ms=10)
                if k:
                    ax.plot(*local['tracks'][k,j],marker='x',color='#ff982b',ms=9,mew=1.8)
                if k==last:
                    ax.plot(*released['tracks'][k,j],marker='+',color='#00dafa',ms=10,mew=1.8)
            fig.supxlabel('White circle: visible ground truth     Orange ×: local visible prediction     Cyan +: released visible prediction',fontsize=9)
            fig.savefig(DEST/'occlusion_case.png',dpi=220);plt.close(fig)
            print('Illustrative case:',clip,'point ID',gt['point_ids'][j],'frames',0,last,t,'eligible clips',len(ranked))
    for c in ('uniform','texture'):
        subset=[r for r in rows if r['condition']==c]
        print(c,[round(np.mean([r[k] for r in subset]),2) for k in ('local_local','local_open','open_local','open_open')])
        print(c,'visibility-only AJ and OA',*[round(np.mean([r[k] for r in subset]),2) for k in ('visibility_only_aj','visibility_only_oa')])
        for tag in ('visible_missed','hidden_reported_visible','reappearance_missed'):
            valid=[r for r in subset if r[tag+'_count']>0]
            print(c, tag, len(valid),'clips, local and open rates (%)',
                  *[round(100*np.mean([r[n+'_'+tag]/r[tag+'_count'] for r in valid]),2) for n in ('local','open')])
    pairs={c:sorted([r for r in rows if r['condition']==c],key=lambda r:(r['category'],r['source_group'])) for c in ('uniform','texture')}
    assert [r['source_group'] for r in pairs['uniform']]==[r['source_group'] for r in pairs['texture']]
    for col in ('local_local','open_open'):
        dif=np.array([b[col]-a[col] for a,b in zip(pairs['uniform'],pairs['texture'])])
        ids=(24*np.arange(4)[None,:,None]+np.random.default_rng(0).integers(24,size=(2000,4,24))).reshape(2000,96)
        print('texture minus uniform:',col,round(dif.mean(),2),np.round(np.quantile(dif[ids].mean(1),[.025,.975]),2))


if __name__=='__main__':
    DEST.mkdir(exist_ok=True)
    learning_curves()
    diagnose()
