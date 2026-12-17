"""Verify both epoch checkpoints and aggregate the four fixed held-out Kubric clips."""
import json
from pathlib import Path
from hashlib import sha256

import torch
from train_wan_alltracker import SHARED, WanAllTracker, KubricMovifDataset, batch, objective


def means(rows):
    return {m:sum(x[m] for x in rows)/len(rows) for m in ("epe","pck4")}


def main():
    torch.set_num_threads(2)
    root=SHARED/"results/wan_alltracker_epoch_16f"
    dataset=KubricMovifDataset(str(SHARED/"data/CoTracker3_Kubric/train"),
                               crop_size=(256,256), seq_len=16, traj_per_sample=256, use_augs=False)
    dataset.seq_names.sort()
    ids=range(496,500)
    stationary=[]
    for index in ids:
        _,coords,vis=batch(dataset,index,3000+index)
        mask=vis[1:] & torch.isfinite(coords[1:]).all(-1)
        err=(coords[1:]-coords[:1]).norm(dim=-1)[mask]
        stationary.append(dict(sequence=dataset.seq_names[index],epe=err.mean().item(),pck4=(err<4).float().mean().item()))
    result=dict(held_out=[dataset.seq_names[i] for i in ids],stationary=means(stationary),modes={})
    for mode in ("frozen","lora"):
        records=[json.loads(s) for s in (root/mode/"metrics.jsonl").read_text().splitlines()]
        train=[x for x in records if "sequence" in x]
        assert [x["step"] for x in train]==list(range(1,497))
        assert {x["sequence"] for x in train}==set(dataset.seq_names[:496])
        assert all(torch.isfinite(torch.tensor([x["loss"],x["grad"]])).all() for x in train)
        validations={x["step"]:x["validation"] for x in records if "validation" in x}
        path=root/mode/"latest.pt"
        checkpoint=torch.load(path,map_location="cpu",weights_only=True)
        assert checkpoint["mode"]==mode and checkpoint["step"]==496
        model=WanAllTracker(mode,16).cuda()
        assert {n for n,p in model.named_parameters() if p.requires_grad}==set(checkpoint["params"])
        model.load_state_dict(checkpoint["params"],strict=False)
        loaded=[]
        with torch.no_grad():
            for index in ids:
                _,epe,pck=objective(model,batch(dataset,index,3000+index))
                loaded.append(dict(sequence=dataset.seq_names[index],epe=epe,pck4=pck))
        for a,b in zip(loaded,validations[496]):
            assert a["sequence"]==b["sequence"]
            assert abs(a["epe"]-b["epe"])<0.02 and abs(a["pck4"]-b["pck4"])<0.002
        result["modes"][mode]=dict(initial=means(validations[0]),after_epoch=means(loaded),
                                   per_sequence=loaded,training_sequences=len(train),steps=496,
                                   checkpoint_sha256=sha256(path.read_bytes()).hexdigest(),
                                   trainable=records[0]["trainable"],gpu=records[0]["gpu"],
                                   job=records[0]["job"], peak_gib=records[-1]["peak_gib"],
                                   devices=[dict(step=r["step"],gpu=r["gpu"],job=r["job"]) for r in records if "gpu" in r],
                                   reload_gpu=torch.cuda.get_device_name(),
                                   max_reload_epe_delta=max(abs(a["epe"]-b["epe"]) for a,b in zip(loaded,validations[496])),
                                   max_reload_pck4_delta=max(abs(a["pck4"]-b["pck4"]) for a,b in zip(loaded,validations[496])))
        del model, checkpoint
    (root/"comparison.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result["modes"],indent=2))


if __name__=="__main__":
    main()
