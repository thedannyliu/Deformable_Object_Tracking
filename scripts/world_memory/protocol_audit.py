"""Runtime checks separating display corruption from observation replacement."""
from pathlib import Path

import numpy as np
import torch

from .core import write_json
from .data import load_episode
from .iws import IWSAdapter
from .rollout import trajectory


def protocol_audit(task,output):
    output=Path(output);output.mkdir(parents=True,exist_ok=False)
    episode=load_episode(task,0);adapter=IWSAdapter(task)
    original,rgb,_=trajectory(adapter,episode,steps=16,seed=0)
    def mask(image,frame):
        value=image.copy()
        if frame>=4:value[24:104,24:104]=.5
        return value
    transformed,display,_=trajectory(adapter,episode,steps=16,seed=0,display_transform=mask)
    delta=float(np.max(np.abs(original-transformed)))
    assert delta<1e-5 and np.max(np.abs(rgb-display))>.01
    a=adapter.encode(episode.rgb[0])[:,None].repeat(1,9,1,1,1)
    b=adapter.encode(255-episode.rgb[0])[:,None].repeat(1,9,1,1,1)
    identical=adapter.encode(np.full_like(episode.rgb[0],127))[:,None]
    actions=np.repeat(episode.conditioning[32:33],10,axis=0)
    before=float((adapter.step(a,actions,0,32)-adapter.step(b,actions,0,32)).abs().max())
    for _ in range(9):
        a=torch.cat([a[:,1:],identical],dim=1)
        b=torch.cat([b[:,1:],identical],dim=1)
    assert torch.equal(a,b)
    after=float((adapter.step(a,actions,0,32)-adapter.step(b,actions,0,32)).abs().max())
    assert after<1e-5
    write_json(output/'audit.json',dict(status='passed',task=task,output_only_latent_max_error=delta,
                overwritten_history_output_difference_before=before,overwritten_history_output_difference_after=after,
                interpretation='Output-only corruption leaves latent dynamics intact. Identical observation replacement erases differing slots by construction; not an empirical forgetting result.',model=adapter.metadata))
