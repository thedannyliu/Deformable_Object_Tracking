from pathlib import Path
import json,os,tempfile,tarfile,shutil
import numpy as np
import prepare_kubric as prep
P=prep.WORK;D=prep.SHARED
selection=json.loads((P/'metadata/source_selection.json').read_text())
entry=next(e for e in selection['archives'] if e['path']=='0488.tar.gz')
prep.update=lambda *a,**kw: print(a,kw,flush=True)
with tempfile.TemporaryDirectory(prefix='dt-diagnose-0488-',dir=os.environ.get('TMPDIR','/tmp')) as tmp:
    archive=Path(tmp)/'0488.tar.gz'
    prep.download(entry,selection['revision'],archive,'0488')
    with tarfile.open(archive,'r:gz') as tar:
        members=[m for m in tar.getmembers() if Path(m.name).name=='0488.npy' and m.isfile()]
        assert len(members)==1
        annotation=Path(tmp)/'0488.npy'
        with tar.extractfile(members[0]) as src, annotation.open('wb') as out: shutil.copyfileobj(src,out)
    a=prep.load_annotations(annotation);c=a['coords'];v=a['visibility']
    bad=~np.isfinite(c).all(axis=-1)
    report={'sequence_id':'0488','source_revision':selection['revision'],
            'archive_sha256':entry['lfs']['oid'],'archive_checksum_verified':True,
            'coords_shape':list(c.shape),'coords_dtype':str(c.dtype),
            'nan_coordinate_values':int(np.isnan(c).sum()),
            'infinite_coordinate_values':int(np.isinf(c).sum()),
            'tracks_with_nonfinite_values':int(bad.any(axis=1).sum()),
            'nonfinite_point_frame_pairs':int(bad.sum()),
            'nonfinite_point_frame_pairs_marked_visible':int((bad & ~v).sum()),
            'frames_with_nonfinite_values':np.where(bad.any(axis=0))[0].tolist(),
            'decision':'exclude from ready training subset; preserve upstream bytes unchanged',
            'reason':'Source trajectory coordinates contain nonfinite values despite a verified source archive checksum.'}
    for dest in [D/'metadata/source_quality_0488.json',P/'metadata/source_quality_0488.json']:
        dest.write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps(report,indent=2),flush=True)
