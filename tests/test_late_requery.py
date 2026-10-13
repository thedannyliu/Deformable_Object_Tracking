"""CPU synthetic tests; no human GT or GPU results are generated."""
import sys
from pathlib import Path
import numpy as np
import pytest
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
import run_late_requery as runner
from event_diagnostics import write_json

@pytest.mark.parametrize('bad_prequery',[False,True])
def test_late_restart_scores_identical_24_frames_excludes_anchor(tmp_path,monkeypatch,bad_prequery):
    labels=[dict(frame_id=t,state='visible',x=10.,y=20.) for t in range(282,307)]
    pack=dict(context_end=392,working_wh=[256,256])
    monkeypatch.setattr(runner,'inputs',lambda c:(pack,dict(labels=labels)))
    review=tmp_path/'review.json';write_json(review,{'synthetic':True})
    roots={}
    for name in ('baseline','early','output'):
        folder=tmp_path/name;folder.mkdir();roots[name]=str(folder)
        tracks=np.tile([10.,20.],(393,1,1));visible=np.ones((393,1),bool)
        if name=='output':
            tracks[:282]=np.nan;visible[:282]=False
            tracks[282]=999  # Wrong anchor output must not enter score.
            tracks[283]=np.nan # Missing prediction stays in denominator.
            if bad_prequery:visible[0]=True
        np.savez(folder/'predictions.npz',tracks=tracks,visible=visible,point_ids=['p1'],queries=[[282,10.,20.]])
        write_json(folder/'run.json',dict(checkpoint_sha256='synthetic'))
    c=dict(scope='synthetic',review=str(review),scored_frames=list(range(283,307)),jobs=[dict(model='test',point_id='p1',status='completed',**roots)])
    path=tmp_path/'campaign.json';write_json(path,c)
    if bad_prequery:
        with pytest.raises(ValueError,match='Prequery'):runner.score(path)
    else:
        runner.score(path)
        report=runner.read_json(tmp_path/'comparison.json');m=report['results'][0]['metrics']
        assert report['anchor_excluded']
        assert m['restart282']['position_count']==24
        assert m['restart282']['finite_count']==23
        assert m['restart282']['pck']['4']==23/24
        assert m['restart120']['pck']['4']==1
