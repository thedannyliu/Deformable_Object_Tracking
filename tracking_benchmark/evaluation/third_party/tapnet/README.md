# Vendored TAP-Vid scorer

`evaluation_datasets.py` is an unmodified copy of `tapnet/tapvid/evaluation_datasets.py` from
[google-deepmind/tapnet](https://github.com/google-deepmind/tapnet) at commit
`c2cbab81cc06092b5f05bfe2da7bfec54e2079c9` (the commit pinned in `configs/trackers.json`),
SHA256 `90cd01e53e23f6d489d3a6cd840cfd93fed4c1a6f4a0dfd373933cc164f0e570`. Apache-2.0, see `LICENSE`.

It is kept here so the VR-Folding scorer (`tracking_benchmark/evaluation/vr_official_metrics.py`)
runs on a fresh clone without cloning tapnet. Only `compute_tapvid_metrics` and
`sample_queries_first` are read, from the file's AST, so its TensorFlow imports never run.
`vr_official_metrics.py` uses `external/tapnet` when that checkout exists, otherwise this copy;
either way it checks the same SHA256.
