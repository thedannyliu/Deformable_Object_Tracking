"""Every metric used in this folder, in one place (losses.py builds its training loss from these).

- TAP-Vid AJ / delta_avg / OA: AllTracker's compute_tapvid_metrics (utils/misc.py), re-exported unchanged so scores
  match eval_ditalltracker.py.
- Distillation fidelity: how closely a student's Q/K, and the matches they make, follow the teacher's.
"""
import torch
import torch.nn.functional as F

from ditalltracker.dit_features import HEAD_DIM
from utils.misc import compute_tapvid_metrics  # noqa: F401  (re-exported)


def feature_cosine(student, teacher):
    """Mean cosine similarity per token and head. Inputs B,T,C,h,w with C = heads*64."""
    s, t = (x.float().unflatten(2, (-1, HEAD_DIM)) for x in (student, teacher))
    return F.cosine_similarity(s, t, dim=3).mean()


def sample_anchors(q, n, anchor_frame_share=0.5, generator=None):
    """Picks n anchor tokens: about `anchor_frame_share` of them in frame 0 (the tracker's anchor frame), the rest
    in random frames. Returns (b, t, idx), each of length n."""
    B, T, _, h, w = q.shape
    b = torch.randint(B, (n,), generator=generator)
    t = torch.randint(T, (n,), generator=generator)
    t[torch.rand(n, generator=generator) < anchor_frame_share] = 0
    return b, t, torch.randint(h * w, (n,), generator=generator)


def match_logits(q, k, anchors):
    """Scaled dot products of each anchor's Q (one per head) with every K token of every frame of its clip.

    q, k: B,T,C,h,w. Returns n, heads, T, h*w (fp32), the attention logits a CogVideoX head would compute."""
    b, t, idx = anchors
    qa = q.flatten(3)[b, t, :, idx].float().unflatten(1, (-1, HEAD_DIM))  # n, heads, 64
    kb = k.flatten(3)[b].float().unflatten(2, (-1, HEAD_DIM))  # n, T, heads, 64, h*w
    return torch.einsum("nhc,nthcj->nhtj", qa, kb) / HEAD_DIM ** 0.5


def correlation_kl(student_logits, teacher_logits, temperature=1.0):
    """KL(teacher || student) of the per-frame match distributions (softmax over each target frame's tokens)."""
    t = F.log_softmax(teacher_logits / temperature, dim=-1)
    s = F.log_softmax(student_logits / temperature, dim=-1)
    return (t.exp() * (t - s)).sum(-1).mean()


def argmax_agreement(student_logits, teacher_logits, w, radius=1):
    """Share of (anchor, frame) pairs whose best-matching token is within `radius` tokens of the teacher's."""
    s, t = student_logits.argmax(-1), teacher_logits.argmax(-1)
    dist = torch.maximum((s // w - t // w).abs(), (s % w - t % w).abs())
    return (dist <= radius).float().mean()


@torch.no_grad()
def fidelity(student_qk, teacher_qk, n_anchors=1024, seed=0):
    """Feature cosine of Q and K, match KL and argmax agreement, on fixed anchors, so runs can be compared."""
    (sq, sk), (tq, tk) = student_qk, teacher_qk
    anchors = sample_anchors(tq, n_anchors, generator=torch.Generator().manual_seed(seed))
    s_logits, t_logits = match_logits(sq, sk, anchors), match_logits(tq, tk, anchors)
    return {
        "cos_q": feature_cosine(sq, tq).item(),
        "cos_k": feature_cosine(sk, tk).item(),
        "match_kl": correlation_kl(s_logits, t_logits).item(),
        "argmax_agree": argmax_agreement(s_logits, t_logits, tq.shape[-1]).item(),
    }
