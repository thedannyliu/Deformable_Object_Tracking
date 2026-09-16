"""Sparse error and raw visibility plots; never interpolate reference positions."""
import argparse,csv,json
from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);a=p.parse_args();run=Path(a.run)
    meta=json.loads((run/'run.json').read_text());pred=np.load(run/'predictions.npz')
    rows=list(csv.DictReader((run/'reference_errors.csv').open()))
    ids=list(map(str,pred['point_ids']));fig,axes=plt.subplots(len(ids),2,figsize=(13,2.5*len(ids)),squeeze=False)
    for j,pid in enumerate(ids):
        threshold=meta.get('visibility_threshold',.9)
        vis_ax,err_ax=axes[j];vis_ax.plot(pred['visibility_score'][:,j],label='model visibility decision score',lw=1)
        vis_ax.axhline(threshold,c='tab:red',ls='--',lw=1,label=f'official threshold {threshold}')
        rr=[r for r in rows if r['point_id']==pid]
        labeled=[r for r in rr if r['reference_state']!='ambiguous']
        vis_ax.scatter([int(r['frame_id']) for r in labeled],[r['reference_state']=='visible' for r in labeled],c='green',s=18,label='human visibility (sparse)')
        positions=[r for r in rr if r['error_256']!='']
        err_ax.scatter([int(r['frame_id']) for r in positions],[float(r['error_256']) for r in positions],c='tab:orange',s=18,label='human-reference position error')
        vis_ax.set_ylim(-.05,1.1);vis_ax.set_ylabel(pid+' visibility');err_ax.set_ylabel(pid+' error (256 px)')
        for ax in [vis_ax,err_ax]:
            for c in meta.get('chunk_boundaries',[])[1:]:ax.axvline(c['start'],color='gray',ls=':',lw=.7)
            ax.set_xlabel('source clip frame');ax.grid(alpha=.15)
        if j==0:vis_ax.legend(fontsize=8);err_ax.legend(fontsize=8)
    fig.suptitle(meta['model']+' | fixed human queries | dotted lines: tracking chunk boundaries')
    fig.tight_layout();fig.savefig(run/'tracking_diagnostics.png',dpi=160);plt.close(fig)
    review=run/'review.html';text=review.read_text()
    if 'tracking_diagnostics.png' not in text:
        review.write_text(text+'<p>下圖左欄是原始可見性分數與人工狀態，右欄是有人工位置的取樣誤差；垂直虛線為 chunk 邊界。沒有對人工位置補插值。</p><img src="tracking_diagnostics.png">')
    print('Diagnostics:',run/'tracking_diagnostics.png')

if __name__=='__main__':main()
