# Training setup

Run from `experiments/cloth_training/`. Training requires CUDA, model weights, prepared clips and the benchmark queue. For Slurm, create `logs/` before submitting and set the partition and account for your cluster.

| Variable | Point it to |
| --- | --- |
| `CLOTH_STORAGE` | Training data, backbone weights and run outputs under `data/`, `checkpoints/` and `results/` |
| `CLOTH_BENCHMARK_ROOT` | Benchmark tree with `data/vr_fair_20261028/` and `results/vr_fair100_20261028/` |
| `CLOTH_EXTERNAL` | Directory containing the [pinned tracker checkouts](../../configs/trackers.json) |
| `CLOTH_PYTHON`, `CLOTH_CPU_PYTHON` | GPU and CPU Python executables used by Slurm; both default to the active `python3` |

The GPU runs used PyTorch 2.7.1+cu128, torchvision 0.22.1+cu128, PEFT 0.15.2, Transformers 4.51.3, Accelerate 1.6.0, NumPy 1.26.4 and the Diffusers fork bundled with DiTracker.

## WAN and native AllTracker

The WAN variant uses layer-15 query/key features, rank-8 LoRA and a learned RGB branch feeding the AllTracker head. Each domain continuation restores its model's Kubric warm-up weights and AdamW state. Steps 497–992 use batch one. Steps 993–25,600 accumulate four clips per update. VR training uses 248 garments with two renders each, disjoint from development and test garments.

| Stage | Entry point |
| --- | --- |
| Prepare data | [Kubric](scripts/prepare_kubric.py), [VR training split and renders](scripts/prepare_vr_training.py) |
| Warm up | [Model, loss and Kubric loader](scripts/train_wan_alltracker.py) |
| Continue on Kubric or cloth | [Matched training](scripts/train_domain_comparison.py), [evaluation](scripts/evaluate_domain_comparison.py) |

## CogVideoX

Both CoTracker3 arms retain the pretrained CogVideoX-2B backbone. The released arm starts from the DiTracker LoRA and tracking weights. The fresh arm initializes those parameters anew. The AllTracker variant uses a learned RGB branch and a dense update head. Checkpoints are selected on four development garments. CoTracker3 uses six refinements at 480×720 and AllTracker uses three at 256×256.

For example, with prepared clips and weights in place, run the 496-step stage for the two CoTracker3 arms. After it completes, submit the continuations:

```sh
mkdir -p logs
first=$(sbatch --parsable scripts/vr_adaptation.sbatch dit_open dit_fresh)
sbatch --dependency=afterok:"$first" scripts/dit_vr_continuation.sbatch dit_open
sbatch --dependency=afterok:"$first" scripts/dit_vr_continuation.sbatch dit_fresh
```

The [initialization code](scripts/vr_adaptation.py) and [continuation schedule](scripts/dit_vr_continuation.py) define the experiment settings. Checkpoint paths, evaluation inputs and source hashes for archived runs are recorded in the [evidence directory](evidence/).
