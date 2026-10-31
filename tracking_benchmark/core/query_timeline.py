"""Common-query initialization and restoration to the original video timeline."""
import numpy as np

def common_query_start(queries,total_frames):
    frames=np.asarray(queries)[:,0]
    assert len(frames) and np.isfinite(frames).all()
    assert np.all(frames==frames.astype(int)) and np.all(frames==frames[0]),'Use one common query frame'
    start=int(frames[0]);assert 0<=start<total_frames
    return start

def restore_timeline(values,start,total_frames,fill=np.nan):
    values=np.asarray(values);assert len(values)==total_frames-start
    if start==0:return values
    restored=np.full((total_frames,*values.shape[1:]),fill,dtype=values.dtype)
    restored[start:]=values
    return restored

def ranges_after_query(ranges,start,total_frames):
    selected=[(max(start,int(s)),int(e)) for s,e in ranges if e>start]
    assert selected[0][0]==start and selected[-1][1]==total_frames
    assert all(s<e for s,e in selected) and all(a[1]==b[0] for a,b in zip(selected,selected[1:]))
    return selected
