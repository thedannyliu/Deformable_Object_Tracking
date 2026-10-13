# VR visibility reference sensitivity

Identical frozen v1 predictions, initial queries, material IDs, GT coordinates and RGB prefixes. Only the visibility reference changes. Full-v2 temporal inference is separate.

| Model | Held-out garment assets | Corrected minus pixel-proxy PCK4 | 95% descriptive source bootstrap CI |
|---|---:|---:|---|
| alltracker | 8 | -10.84 pp | [-14.33, -7.56] pp |
| cotracker3_online | 8 | -10.27 pp | [-14.54, -6.48] pp |
| tapnextpp | 8 | -10.03 pp | [-14.35, -6.09] pp |
| trackon2 | 8 | -10.02 pp | [-13.48, -7.17] pp |

This is a denominator/visibility-reference effect, not a change in the tracker. The pixel proxy left375samples unknown and disagreed on187jointly known visibility samples across all10development+held-out assets. Five raw mesh-ID initialization flags across threeassets were duplicate representations of the same material node, not actual annotation errors. All frozen initial queries are unambiguously visible after consistent material-equivalence validation.

Eight distinct held-out garment assets are exploratory. Geometric thin-shell visibility has no external hands, texture or surface-side identity guarantee. No future GT is used to refine inputs. See [protocol](PROTOCOL.md) and [exact measurements](reference_sensitivity.json).
