"""Continuous ray/triangle visibility audit for fixed-index thin-shell material nodes."""
import argparse
from pathlib import Path
import numpy as np
from tracking_benchmark.core.event_diagnostics import ROOT,read_json,write_json,sha


def material_equivalence(canonical,poses,tolerance=1e-6):
    # Reference-only: retain original query IDs/coordinates; validate duplicates, never rematch predictions.
    canonical=np.asarray(canonical);poses=np.asarray(poses);_,initial=np.unique(np.c_[canonical,poses[0]],axis=0,return_inverse=True)
    classes=np.empty(len(canonical),int);representatives=[];label=0
    for g in range(initial.max()+1):
        members=np.flatnonzero(initial==g);clusters=[]
        for j in members:
            matched=None
            for c,r in clusters:
                if np.max(np.abs(poses[:,j]-poses[:,r]))<=tolerance:matched=c;break
            if matched is None:matched=label;label+=1;clusters.append((matched,int(j)));representatives.append(int(j))
            classes[j]=matched
    return classes,np.array(representatives)

def exact_visibility(vertices,faces,k,ids,wh,tol=1e-6,material_classes=None):
    v=np.asarray(vertices,float);faces=np.asarray(faces,int);target=v[ids];proj=v@np.asarray(k).T;uv=proj[:,:2]/proj[:,2:];tri=uv[faces];z=v[faces,2];q=uv[ids];inside_image=(target[:,2]>0)&(q[:,0]>=0)&(q[:,0]<wh[0])&(q[:,1]>=0)&(q[:,1]<wh[1]);p0,p1,p2=tri[:,0],tri[:,1],tri[:,2]
    den=(p1[:,1]-p2[:,1])*(p0[:,0]-p2[:,0])+(p2[:,0]-p1[:,0])*(p0[:,1]-p2[:,1]);safe=np.where(np.abs(den)>1e-12,den,1.)
    a=((p1[None,:,1]-p2[None,:,1])*(q[:,None,0]-p2[None,:,0])+(p2[None,:,0]-p1[None,:,0])*(q[:,None,1]-p2[None,:,1]))/safe[None]
    b=((p2[None,:,1]-p0[None,:,1])*(q[:,None,0]-p2[None,:,0])+(p0[None,:,0]-p2[None,:,0])*(q[:,None,1]-p2[None,:,1]))/safe[None];c=1-a-b
    hits=(np.minimum(np.minimum(a,b),c)>=-1e-7)&(np.abs(den)[None]>1e-12)&(z>0).all(-1)[None];depth=1/np.maximum(a/z[None,:,0]+b/z[None,:,1]+c/z[None,:,2],1e-12);minimum=np.min(np.where(hits,depth,np.inf),axis=1)
    tolerance=tol*np.maximum(1,np.abs(target[:,2]));gap=target[:,2]-minimum;visible=inside_image&(gap<=tolerance)
    # Nonincident coplanar surface at the target is ambiguous material visibility.
    classes=np.arange(len(v)) if material_classes is None else np.asarray(material_classes)
    incident=(classes[faces][None]==classes[np.array(ids)][:,None,None]).any(-1);tied=hits&(np.abs(depth-target[:,None,2])<=tolerance[:,None])&~incident;ambiguous=visible&tied.any(1);known=(~inside_image)|(np.isfinite(minimum)&~ambiguous);return visible&known,known,gap

def audit(plan,output):
    import zarr
    rows=[]
    for s in read_json(plan)['clips']:
        if s['dataset']!='VR-Folding-rendered':continue
        clip=ROOT/s['path'];m=read_json(clip/'metadata.json');root=ROOT/m['source_path'];sel=read_json(root/'selection.json');g=m['source_group'];names=sel['samples'][g];z=zarr.open(root/'extracted/vr_folding_dataset.zarr'/g.split('_')[1],mode='r');ids=[int(q['point_id']) for q in read_json(clip/'queries.json')];center=np.array(m['renderer']['center']);k=np.array(m['renderer']['intrinsics']);vv=[];kk=[];gaps=[]
        first=z['samples'][names[0]]['mesh'];poses=np.array([z['samples'][n]['mesh/cloth_verts'][:] for n in names]);classes,_=material_equivalence(first['cloth_nocs_verts'][:],poses)
        for n in names:
            mesh=z['samples'][n]['mesh'];v=mesh['cloth_verts'][:];vc=np.c_[v[:,0]-center[0],v[:,2]-center[2],1-(v[:,1]-center[1])];a,b,c=exact_visibility(vc,mesh['cloth_faces_tri'][:],k,ids,m['working_wh'],material_classes=classes);vv.append(a);kk.append(b);gaps.append(c)
        old=np.load(clip/'gt.npz');vv=np.array(vv);kk=np.array(kk);qv=vv[0]&kk[0];folder=output/clip.name;folder.mkdir(parents=True,exist_ok=True);np.savez_compressed(folder/'ray_visibility.npz',visible=vv,visibility_labeled=kk,gap=np.array(gaps),point_ids=old['point_ids'])
        rows.append(dict(clip=clip.name,source_group=g,split=s['split'],initial_queries=ids,initial_exact_visible=qv.tolist(),invalid_initial_count=int((~qv).sum()),proxy_ray_known_disagreement=int(((vv!=old['visible'])&kk&old['visibility_labeled']).sum()),proxy_unknown_ray_known=int((~old['visibility_labeled']&kk).sum()),proxy_visible_ray_hidden=int((old['visible']&~vv&kk).sum()),exact_known_count=int(kk.sum()),all_samples_count=int(kk.size),reference='continuous thin-shell ray/triangle, no hand/external occluders; coplanar nonincident contact unknown',tol=1e-6))
    write_json(output/'ray_visibility_audit.json',dict(scope='Synthetic renderer reference audit; no inference inputs modified; old proxy kept',rows=rows,adapter_sha256=sha(__file__)));print(rows,flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--plan',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True);audit(a.plan,a.output)
