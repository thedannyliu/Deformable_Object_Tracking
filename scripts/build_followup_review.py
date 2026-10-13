"""Build a standalone blind, dense follow-up annotation page; never infer labels."""
import argparse
import base64
from pathlib import Path
import cv2
import numpy as np
from event_diagnostics import ROOT, read_json, write_json, sha, pack_fingerprint, reference_rows, validate_review


def build(output):
    parent = ROOT / 'results/material_identity_pilot_20261012'
    oldpack, review = read_json(parent/'events.json'), read_json(parent/'event_review.json')
    accepted = {e['event_id']:e for e in validate_review(oldpack, review)}
    e = accepted['youtube_wipe_table_e1']
    if output.exists():
        raise ValueError('Output exists; preserve existing review')
    prepared = ROOT/e['prepared']
    if sha(prepared/'frame_mapping.csv') != e['frame_mapping_sha256'] or sha(prepared/'metadata.json') != e['metadata_sha256']:
        raise ValueError('Prepared metadata changed')
    rgb = np.load(prepared/'rgb.npy', mmap_mode='r')
    mapping = reference_rows(prepared/'frame_mapping.csv')
    pack = dict(schema='material-followup-review-v1', parent_pack_id=oldpack['pack_id'],
        parent_review_sha256=sha(parent/'event_review.json'), clip=e['clip'], point_id=e['point_id'],
        query=e['query'], identity_definition=e['adjudication']['identity_definition'],
        previous_labels=e['adjudication']['labels'], reviewer=review['reviewer'],
        working_wh=e['working_wh'], context_start=e['query']['frame_id'], context_end=len(rgb)-1,
        source_frames={str(i):int(r['source_frame_id']) for i,r in enumerate(mapping)},
        source_sha256=e['source_sha256'], frame_mapping_sha256=e['frame_mapping_sha256'],
        metadata_sha256=e['metadata_sha256'], rgb_sha256=sha(prepared/'rgb.npy'),
        windows=[dict(id='wipe_motion_138_198',start=138,end=198,title='擦桌大幅移動：138–198'),
                 dict(id='wipe_reappearance_282_306',start=282,end=306,title='擦桌後續再現與移動：282–306')],
        purpose='Dense identity review only; fixed windows, no new oracle anchors or prediction overlays.')
    pack['pack_id']=pack_fingerprint(pack)
    images={}
    for t in range(pack['context_start'],len(rgb)):
        ok,encoded=cv2.imencode('.jpg',cv2.cvtColor(rgb[t],cv2.COLOR_RGB2BGR),[cv2.IMWRITE_JPEG_QUALITY,85])
        if not ok: raise ValueError('JPEG export failed')
        images[str(t)]='data:image/jpeg;base64,'+base64.b64encode(encoded).decode()
    import json
    template=(ROOT/'scripts/templates/followup_review.html').read_text()
    page=template.replace('__PACK__',json.dumps(pack,ensure_ascii=False).replace('<','\\u003c')).replace('__IMAGES__',json.dumps(images))
    output.mkdir(parents=True)
    write_json(output/'pack.json',pack)
    (output/'followup_review.html').write_text(page)
    print(f'{output}/followup_review.html ({len(page.encode())/2**20:.1f} MiB); 86 new labels; existing labels unchanged')


def validate(pack, review):
    if pack_fingerprint(pack)!=pack['pack_id'] or review.get('pack_id')!=pack['pack_id'] or review.get('schema')!=pack['schema'] or review.get('parent_review_sha256')!=pack['parent_review_sha256']:
        raise ValueError('Pack/review provenance mismatch')
    if not str(review.get('reviewer','')).strip(): raise ValueError('Reviewer required')
    expected={w['id']:w for w in pack['windows']};seen=set();accepted=[]
    for w in review.get('windows',[]):
        if w['id'] not in expected or w['id'] in seen: raise ValueError('Unknown/duplicate window')
        seen.add(w['id'])
        if w.get('confirmed') is not True: continue
        e=expected[w['id']]
        if w.get('identity_definition')!=pack['identity_definition']: raise ValueError('Identity changed')
        if [r['frame_id'] for r in w['labels']]!=list(range(e['start'],e['end']+1)):raise ValueError('Incomplete window')
        for r in w['labels']:
            if r['source_frame_id']!=pack['source_frames'][str(r['frame_id'])]:raise ValueError('Source mapping changed')
            if r['state'] not in ('visible','occluded','out_of_frame','ambiguous'):raise ValueError('Unreviewed label')
            if r['state']=='visible':
                xy=[r.get('x'),r.get('y')]
                if any(not isinstance(v,(int,float)) or isinstance(v,bool) for v in xy) or not np.isfinite(xy).all() or not all(0<=v<lim for v,lim in zip(xy,pack['working_wh'])):raise ValueError('Invalid position')
            elif r.get('x') is not None or r.get('y') is not None:raise ValueError('Hidden position supplied')
        accepted.append(w)
    return accepted


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path);p.add_argument('--pack',type=Path);p.add_argument('--review',type=Path);a=p.parse_args()
    if a.review:
        print('Confirmed windows:',len(validate(read_json(a.pack),read_json(a.review))))
    elif a.output: build(a.output)
    else:p.error('Use --output, or --pack and --review')
