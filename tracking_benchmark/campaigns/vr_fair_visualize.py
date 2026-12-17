"""Aggregate figure and transparently selected six-model synchronized example."""
from tracking_benchmark import repository_relative_path
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFont
from tracking_benchmark.campaigns.vr_fair_report import MODELS,LABELS,ROOT
from tracking_benchmark.campaigns.vr_fair_worker import write


def select_example(rows,summary,cohort):
    global_scores=np.array([next(s for s in summary if s['model']==m)['conditions']['uniform']['delta_avg']['mean'] for m in MODELS])
    lookup={(r['group'],r['condition'],r['model']):r for r in rows}
    pairs=[(i,j) for i in range(6) for j in range(i+1,6) if abs(global_scores[i]-global_scores[j])>=.02]
    records=[]
    for g in cohort:
        values=np.array([lookup[g,'uniform',m]['metrics']['delta_avg'] for m in MODELS])
        agreement=float(np.mean([np.sign(values[i]-values[j])==np.sign(global_scores[i]-global_scores[j]) for i,j in pairs])) if pairs else 1.
        records.append(dict(group=g,delta_avg=values.tolist(),spread=float(np.ptp(values)),
                            rank_agreement=agreement,mean_absolute_distance_to_overall=float(np.abs(values-global_scores).mean())))
    median=float(np.median([r['spread'] for r in records]))
    eligible=[r for r in records if r['spread']>=median and r['rank_agreement']>=.8]
    fallback=not eligible
    if fallback:
        best=max(r['rank_agreement'] for r in records)
        eligible=[r for r in records if r['rank_agreement']==best]
    chosen=min(eligible,key=lambda r:(r['mean_absolute_distance_to_overall'],-r['spread'],r['group']))
    return dict(selected=chosen,all_candidates=records,overall_uniform_delta=global_scores.tolist(),
                eligible_count=len(eligible),fallback=fallback,median_spread=median,condition='uniform',
                rule='Uniform only; >=median spread and >=80% pairwise ordering agreement for overall gaps>=2pp; then minimum absolute distance to six-model overall scores; tie by larger spread, then source ID. If none eligible, maximum ordering agreement then same closeness rule.',
                interpretation='Outcome-selected illustrative example, not independent evidence; aggregate table remains primary')


def render(root,docs):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import imageio_ffmpeg
    summary=json.loads((root/'report.json').read_text())
    rows=[json.loads(p.read_text()) for p in (root/'scores_official_v1').glob('*/*.json')]
    selection=select_example(rows,summary['summary'],summary['cohort'])
    out=root/'visualization';out.mkdir(parents=True,exist_ok=True)
    write(out/'selection.json',selection)
    lookup={(r['group'],r['condition'],r['model']):r for r in rows}
    group=selection['selected']['group'];first=lookup[group,'uniform',MODELS[0]]
    clip=ROOT/first['path'];rgb=np.load(clip/'rgb.npy');gt=np.load(clip/'gt.npz')
    meta=json.loads((clip/'metadata.json').read_text())
    predictions=[np.load(ROOT/lookup[group,'uniform',m]['output']/'predictions.npz') for m in MODELS]
    fontpath='/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf'
    if not Path(fontpath).exists():fontpath='/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
    try:font=ImageFont.truetype(fontpath,20);small=ImageFont.truetype(fontpath,16)
    except OSError:font=small=ImageFont.load_default()
    colors=[tuple(int(255*x) for x in plt.get_cmap('tab20')(i)[:3]) for i in range(gt['tracks'].shape[1])]
    w,h=512,580
    def frame(t):
        canvas=Image.new('RGB',(3*w,2*h),(248,248,248));d=ImageDraw.Draw(canvas)
        for idx,(model,pred) in enumerate(zip(MODELS,predictions)):
            ox=(idx%3)*w;oy=(idx//3)*h
            canvas.paste(Image.fromarray(rgb[t]).resize((512,512)),(ox,oy+48))
            score=selection['selected']['delta_avg'][idx]*100
            d.text((ox+8,oy+4),f'{LABELS[model]} | clip delta avg {score:.1f}%',font=font,fill='black')
            d.text((ox+8,oy+27),'GT: ring | prediction: square visible / X hidden',font=small,fill='black')
            for j,color in enumerate(colors):
                gx,gy=gt['tracks'][t,j]*2+[ox,oy+48]
                px,py=pred['tracks'][t,j]*2+[ox,oy+48]
                if gt['visible'][t,j] and gt['position_labeled'][t,j] and gt['visibility_labeled'][t,j]:
                    if np.isfinite([px,py]).all() and ox<=px<ox+512 and oy+48<=py<oy+560:
                        d.line((gx,gy,px,py),fill=color,width=1)
                    d.ellipse((gx-6,gy-6,gx+6,gy+6),outline=color,width=2)
                if np.isfinite([px,py]).all() and ox<=px<ox+512 and oy+48<=py<oy+560:
                    if pred['visible'][t,j]:d.rectangle((px-3,py-3,px+3,py+3),fill=color)
                    else:
                        d.line((px-4,py-4,px+4,py+4),fill=color,width=2)
                        d.line((px-4,py+4,px+4,py-4),fill=color,width=2)
            source_frame=meta['source_frame_ids'][t]
            d.text((ox+8,oy+562),f'Export {t}/{len(rgb)-1} | source frame {source_frame} | uniform',font=small,fill='black')
        return canvas
    writer=imageio_ffmpeg.write_frames(str(out/'six_models.mp4'),(3*w,2*h),fps=8,codec='libx264',
                                      pix_fmt_in='rgb24',pix_fmt_out='yuv420p',macro_block_size=2,
                                      output_params=['-crf','20','-threads','1','-movflags','+faststart'])
    writer.send(None)
    try:
        for t in range(len(rgb)):writer.send(np.asarray(frame(t)))
    finally:writer.close()
    # Fixed temporal snapshots; no frame selection by model success.
    times=[0,len(rgb)//3,2*len(rgb)//3,len(rgb)-1]
    sheet=Image.new('RGB',(3*w*2,2*h*2),'white')
    for i,t in enumerate(times):sheet.paste(frame(t),((i%2)*3*w,(i//2)*2*h))
    sheet.save(out/'six_models_contact.png')
    fig,ax=plt.subplots(figsize=(12,4.5),layout='constrained')
    positions=np.arange(len(MODELS))
    for k,condition in enumerate(['uniform','texture']):
        stats=[next(s for s in summary['summary'] if s['model']==m)['conditions'][condition]['delta_avg'] for m in MODELS]
        means=np.array([s['mean']*100 for s in stats]);intervals=np.array([s['ci95'] for s in stats])*100
        ax.bar(positions+(k-.5)*.36,means,.36,label=condition,
               yerr=np.maximum(0,np.array([means-intervals[:,0],intervals[:,1]-means])),capsize=3)
    ax.set_xticks(positions,[LABELS[m] for m in MODELS],rotation=12);ax.set_ylim(0,100)
    ax.set_ylabel('Official TAP-Vid delta average (%)');ax.legend()
    ax.set_title(f'{summary["assets"]} held-out garment assets | paired appearance | descriptive 95% asset bootstrap CI')
    ax.spines[['top','right']].set_visible(False)
    fig.savefig(out/'aggregate.png',dpi=180);fig.savefig(out/'aggregate.pdf');plt.close(fig)
    write(out/'manifest.json',dict(status=summary['status'],assets=summary['assets'],sample=group,
          condition='uniform',frames=len(rgb),playback_fps=8,
          playback_scope='8 exported observations/sec for presentation only; not source capture FPS',
          fixed_snapshot_exports=times,selection_file='selection.json',
          aggregate='aggregate.png',video='six_models.mp4',contact='six_models_contact.png'))
    relative=Path('../../../')/repository_relative_path(root, ROOT)/'visualization'
    text=f'''# Joint visualization

Status: {summary['status']}; {summary['assets']} held-out assets. [Numerical tables](RESULTS.md).

![Aggregate comparison]({relative}/aggregate.png)

[Six-model synchronized video]({relative}/six_models.mp4) · [Four fixed timestamps]({relative}/six_models_contact.png) · [Selection audit]({relative}/selection.json)

Example: **{group}**, uniform appearance. Same RGB, source frames and16query IDs in all six panels. Rings show visible GT; squares show predicted-visible points; crosses show predicted-hidden locations. Hidden predictions remain visible in this diagnostic so localization errors are not concealed.

The example was selected after scoring for above-median model separation and agreement with aggregate ordering, then proximity to the six-model aggregate scores. This is an illustrative outcome-selected example, not independent evidence. Ordering agreement: {selection['selected']['rank_agreement']:.0%}; fallback used: {selection['fallback']}. Full candidate statistics and exact rule are in the selection audit. Snapshot times are fixed at start, one-third, two-thirds and end. Video plays at8exported observations/sec, not source capture FPS.
'''
    (docs/'VISUALIZATION.md').write_text(text)
    return selection


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--docs',type=Path,required=True)
    a=p.parse_args();render(a.root.resolve(),a.docs.resolve())
