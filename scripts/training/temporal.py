"""Learn an early-accept cutoff on Kubric."""
import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from calibration import load_shards
from tracking_benchmark.recovery.temporal_model import FEATURES, MAX_FRAMES, SCHEMA, TemporalModel


def prefix_mask(lengths):
    return np.arange(MAX_FRAMES) < lengths[:, None]


def fit_logistic(rows, lengths, labels):
    available = prefix_mask(lengths)
    data = rows[available]
    prefix_labels = np.broadcast_to(labels[:, None], available.shape)[available]
    # Each proposal contributes the same weight whether it survives one frame or three.
    weights = np.broadcast_to((1 / lengths)[:, None], available.shape)[available] / len(lengths)
    center = np.average(data, weights=weights, axis=0)
    scale = np.sqrt(np.average((data - center) ** 2, weights=weights, axis=0))
    scale = np.where(scale > 1e-8, scale, 1)
    x = (data - center) / scale

    def loss(params):
        w, bias = params[:-1], params[-1]
        logit = x @ w + bias
        value = weights @ (np.logaddexp(0, logit) - prefix_labels * logit) + .005 * (w @ w)
        residual = weights * (expit(logit) - prefix_labels)
        return value, np.r_[x.T @ residual + .01 * w, residual.sum()]

    fitted = minimize(loss, np.zeros(len(FEATURES) + 1), jac=True, method='L-BFGS-B')
    if not fitted.success:
        raise RuntimeError(f'Could not fit the temporal classifier: {fitted.message}')
    return TemporalModel(fitted.x[:-1], center, scale, fitted.x[-1], 0)


def first_accept(logits, cutoff):
    good = logits >= cutoff
    return np.where(good.any(axis=1), good.argmax(axis=1), -1)


def fixed_accept(lengths, original, frames):
    return np.where(original & (lengths >= frames), frames - 1, -1)


def choose_cutoff(logits, labels, budget):
    scores = np.unique(logits[np.isfinite(logits)])
    if not len(scores):
        raise ValueError('The original neighborhood gate passed no Kubric validation proposals')
    cutoffs = np.r_[scores[-1] + 1e-9, ((scores[1:] + scores[:-1]) / 2)[::-1], scores[0] - 1e-9]

    def rank(cutoff):
        delays = first_accept(logits, cutoff)
        false = int(((delays >= 0) & ~labels).sum())
        correct = delays[(delays >= 0) & labels]
        return (false <= budget, len(correct), -float(correct.mean()) if len(correct) else -np.inf, -false)

    return float(max(cutoffs, key=rank))


def metrics(labels, delays):
    accepted = delays >= 0
    correct = accepted & labels
    count, hits, positives = int(accepted.sum()), int(correct.sum()), int(labels.sum())
    return dict(accepted=count, correct_accepts=hits, false_accepts=count - hits,
                precision=hits / count if count else None, recall=hits / positives if positives else None,
                mean_correct_delay_frames=float(delays[correct].mean()) if hits else None,
                accepted_at_frames={str(i + 1): int((delays == i).sum()) for i in range(MAX_FRAMES)})


def fit_temporal(splits):
    datasets = {name: load_shards(paths, 'lengths') for name, paths in splits.items()}
    if any(not len(data[2]) for data in datasets.values()) or len(np.unique(datasets['train'][2])) != 2:
        raise ValueError('Need both training labels and candidate episodes in every split')
    model = fit_logistic(*datasets['train'][:3])
    logits = {name: np.where(prefix_mask(lengths) & original[:, None], model.logits(rows), -np.inf)
              for name, (rows, lengths, _, original) in datasets.items()}
    _, lengths, labels, original = datasets['validation']
    if not np.any(labels & original):
        raise ValueError('No validation positives passed the original neighborhood gate; collect more targets')
    budget = metrics(labels, fixed_accept(lengths, original, MAX_FRAMES))['false_accepts']
    model.cutoff = choose_cutoff(logits['validation'], labels, budget)
    report = dict(cutoff_logit=model.cutoff, validation_false_accept_budget=budget,
                  scope='One accept per proposal episode on the frozen baseline, after the original neighborhood gate and before backward verification',
                  cutoff_policy='maximize correct accepts within the fixed 3-frame validation false-accept budget, then minimize mean correct delay and false accepts',
                  splits={})
    for name, (_, lengths, labels, original) in datasets.items():
        fixed = {f'fixed_{i}_frames': metrics(labels, fixed_accept(lengths, original, i))
                 for i in range(1, MAX_FRAMES + 1)}
        report['splits'][name] = dict(clips=len(splits[name]), episodes=len(labels), positives=int(labels.sum()),
                                     **fixed, learned=metrics(labels, first_accept(logits[name], model.cutoff)))
    artifact = dict(schema=SCHEMA, features=list(FEATURES), max_frames=MAX_FRAMES,
                    weights=model.weights.tolist(), center=model.center.tolist(), scale=model.scale.tolist(),
                    bias=model.bias, cutoff=model.cutoff)
    return artifact, report
