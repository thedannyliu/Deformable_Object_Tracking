"""Distillation losses. Feature regression alone does not preserve matching, so most of the weight is on matching:
the per-frame softmax over Q.K that DiTracker's cost and DiTallTracker's DiTCorrBlock are built from."""
import torch
import torch.nn.functional as F

from cogvideox_distill.metrics import correlation_kl, feature_cosine, match_logits, sample_anchors


def gt_match_loss(q, k, trajs, visibs, stride=16, max_points=256):
    """Cross-entropy that frame-0 Q of each ground-truth track matches K at its true token in later frames.

    q, k: B,T,C,h,w (one head); trajs: B,T,N,2 (x, y pixels); visibs: B,T,N. Points must be visible in frame 0."""
    B, T, C, h, w = q.shape
    losses = []
    for b in range(B):
        keep = visibs[b, 0] > 0.5
        xy, vis = trajs[b][:, keep][:, :max_points], visibs[b][:, keep][:, :max_points] > 0.5
        if xy.shape[1] == 0:
            continue
        grid = torch.stack([xy[0, :, 0] / (w * stride) * 2 - 1, xy[0, :, 1] / (h * stride) * 2 - 1], -1)
        qa = F.grid_sample(q[b, 0:1].float(), grid[None, None], align_corners=False)[0, :, 0].T  # N,C
        logits = torch.einsum("nc,tcj->tnj", qa, k[b].float().flatten(2)) / C ** 0.5  # T,N,h*w
        col = (xy[..., 0] / stride).long().clamp(0, w - 1)
        row = (xy[..., 1] / stride).long().clamp(0, h - 1)
        target = row * w + col  # T,N
        vis[0] = False  # frame 0 is the query frame
        if vis.any():
            losses.append(F.cross_entropy(logits[vis], target[vis]))
    return torch.stack(losses).mean() if losses else q.sum() * 0


def distill_loss(student_qk, teacher_qk, w_feat=1.0, w_match=1.0, n_anchors=512, temperature=1.0,
                 trajs=None, visibs=None, w_gt=0.0):
    (sq, sk), (tq, tk) = student_qk, teacher_qk
    terms = {
        "feat": (2 - feature_cosine(sq, tq) - feature_cosine(sk, tk))
                + F.smooth_l1_loss(sq.float(), tq.float()) + F.smooth_l1_loss(sk.float(), tk.float()),
    }
    anchors = sample_anchors(tq, n_anchors)
    terms["match"] = correlation_kl(match_logits(sq, sk, anchors), match_logits(tq, tk, anchors), temperature)
    total = w_feat * terms["feat"] + w_match * terms["match"]
    if w_gt > 0 and trajs is not None:
        terms["gt"] = gt_match_loss(sq, sk, trajs, visibs)
        total = total + w_gt * terms["gt"]
    return total, {k: v.item() for k, v in terms.items()}
