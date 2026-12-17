"""Fit the shared per-neighbor layer on cached labeled candidate rows."""
import numpy as np
import torch
from torch import nn

from calibration import load_shards
from tracking_benchmark.recovery.neighborhood_model import FEATURES, HIDDEN, SCHEMA


class NeighborhoodNetwork(nn.Module):
    def __init__(self):
        super().__init__()
        self.encoder = nn.Linear(len(FEATURES), HIDDEN)
        self.output = nn.Linear(2 * HIDDEN + 1, 1)

    def forward(self, rows, mask):
        encoded = self.encoder(rows).relu().masked_fill(~mask[..., None], 0)
        count = mask.sum(dim=1, keepdim=True)
        pooled = torch.cat((encoded.sum(dim=1) / count.clamp(min=1),
                            encoded.amax(dim=1), count / rows.shape[1]), dim=1)
        return self.output(pooled).squeeze(-1)

    def export(self, cutoff, neighbor_count):
        return dict(schema=SCHEMA, features=list(FEATURES), cutoff=float(cutoff),
                    neighbor_count=neighbor_count, encoder_weight=self.encoder.weight.tolist(),
                    encoder_bias=self.encoder.bias.tolist(), output_weight=self.output.weight[0].tolist(),
                    output_bias=self.output.bias.item())


def load_rows(paths):
    rows, mask, labels, original = load_shards(paths, 'mask')
    return torch.from_numpy(rows), torch.from_numpy(mask), torch.from_numpy(labels), original


def fit_network(train, validation, seed, epochs=40):
    torch.manual_seed(seed)
    model = NeighborhoodNetwork()
    optimizer = torch.optim.AdamW(model.parameters(), lr=0.003)
    loss = nn.BCEWithLogitsLoss()
    best_loss = float('inf')
    best_state = None
    for epoch in range(epochs):
        for batch in torch.randperm(len(train[2])).split(256):
            rows, mask, labels = (array[batch] for array in train[:3])
            value = loss(model(rows, mask), labels)
            optimizer.zero_grad()
            value.backward()
            optimizer.step()
        with torch.inference_mode():
            val_loss = loss(model(*validation[:2]), validation[2]).item()
        if val_loss < best_loss:
            best_loss, best_epoch = val_loss, epoch + 1
            best_state = {key: param.detach().clone() for key, param in model.state_dict().items()}
    if best_state is None:
        raise ValueError('Nonfinite validation loss')
    model.load_state_dict(best_state)
    return model, best_epoch, best_loss


def acceptance_cutoff(logits, target_count):
    scores, counts = np.unique(np.asarray(logits, dtype=np.float64), return_counts=True)
    above = np.r_[0, np.cumsum(counts[::-1])]
    cutoffs = np.r_[scores[-1] + 1e-5, (scores[1:] + scores[:-1])[::-1] / 2,
                    scores[0] - 1e-5]
    return cutoffs[np.abs(above - target_count).argmin()]


def metrics(labels, accepted):
    accepted = np.asarray(accepted, dtype=bool)
    count = int(accepted.sum())
    positives = int(labels.sum())
    correct = int(labels[accepted].sum())
    return dict(candidates=len(labels), positives=positives, accepted=count, correct_accepts=correct,
                false_accepts=count - correct, acceptance_rate=count / len(labels),
                precision=correct / count if count else None, recall=correct / positives if positives else None)


def fit(splits, seed, neighbor_count):
    datasets = {name: load_rows(paths) for name, paths in splits.items()}
    reports = {}
    for name, split in datasets.items():
        labels = split[2].numpy()
        if not len(labels) or (name in ('train', 'validation') and len(np.unique(labels)) != 2):
            raise ValueError(f'{name}: {len(labels)} candidates and {int(labels.sum())} positives. '
                             'Collect more clips or query targets in a new session.')
        reports[name] = dict(clips=len(splits[name]),
                             original_neighborhood=metrics(labels, split[3]))

    model, epoch, loss = fit_network(datasets['train'], datasets['validation'], seed)
    with torch.inference_mode():
        logits = {name: model(*split[:2]).numpy() for name, split in datasets.items()}
    cutoff = acceptance_cutoff(logits['validation'], datasets['validation'][3].sum())
    for name, split in datasets.items():
        reports[name]['learned_neighborhood'] = metrics(split[2].numpy(), logits[name] >= cutoff)
    summary = dict(best_epoch=epoch, validation_bce=loss, cutoff_logit=float(cutoff),
                   cutoff_policy='nearest to original neighborhood acceptance count on validation; ties reject more',
                   splits=reports)
    return model.export(cutoff, neighbor_count), summary
