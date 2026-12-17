"""Measure which reporting errors the fixed temporal rule changes on the held-out garments."""
import csv
import json
import numpy as np
from vr_visibility_hysteresis import OUT,FINAL,AUDIT,ROOT,visibility


def main():
    choice=json.loads((OUT/'development_selection.json').read_text())
    refs={r['clip']:r for r in csv.DictReader((FINAL/'final_report/visibility_swap.csv').open())}
    rows=[]
    for p in sorted((AUDIT/'results/vr_fair100_20261028/queue/alltracker').glob('*.json')):
        item=json.loads(p.read_text())
        if item['split']!='evaluation':continue
        name=item['clip']
        with np.load(AUDIT/item['path']/'gt.npz') as gt:
            truth=gt['visible'].astype(bool)
            known=gt['visibility_labeled'].astype(bool)
            visible=known & truth
            recent=np.zeros_like(visible)
            onset=visible[1:] & known[:-1] & ~truth[:-1]
            for offset in (1,2,3):
                if offset>1:onset=onset[:-1] & visible[offset:]
                recent[offset:] |= onset
            masks={'hidden_reported_visible':known & ~truth,'visible_missed':visible.copy(),'reappearance_missed':recent}
            for k,mask in masks.items():
                mask[0]=False
                assert int(mask.sum())==int(refs[name][k+'_count'])
            for step,folder in [(25600,FINAL/'vr'),(26096,ROOT/'results/wan_vr_occlusion_trial/score_26096/weighted')]:
                with np.load(folder/(name+'.npz')) as pred:
                    np.testing.assert_array_equal(gt['point_ids'],pred['point_ids'])
                    assert str(pred['rgb_sha256'])==item['rgb_sha256'] and str(pred['query_sha256'])==item['query_sha256']
                    prob=pred['visibility_score']
                    for tag,mask in masks.items():
                        row={k:item[k] for k in ('clip','source_group','category','condition')}
                        row.update(step=step,event=tag,denominator=int(mask.sum()))
                        for label,low,high in [('raw',.6,.6),('static',choice['static_cutoff'],choice['static_cutoff']),('temporal',choice['low'],choice['high'])]:
                            reported=visibility(prob,low,high)
                            err=reported if tag=='hidden_reported_visible' else ~reported
                            row[label]=int(np.sum(mask & err))
                        if step==25600:assert row['raw']==int(refs[name]['local_'+tag])
                        rows.append(row)
    assert len(rows)==192*2*3
    tmp=OUT/'event_counts.tmp'
    with tmp.open('w') as f:
        writer=csv.DictWriter(f,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    tmp.replace(OUT/'event_counts.csv')
    for step in (25600,26096):
        for app in ('uniform','texture'):
            for tag in ('hidden_reported_visible','visible_missed','reappearance_missed'):
                sub=[r for r in rows if r['step']==step and r['condition']==app and r['event']==tag and r['denominator']>0]
                print(step,app,tag,len(sub),{k:round(100*np.mean([r[k]/r['denominator'] for r in sub]),2) for k in ('raw','static','temporal')},flush=True)


if __name__=='__main__':main()
