"""Fine-tune DiTAllTracker from the released AllTracker weights on Kubric.

A copy of train_stage1.py's loop, trimmed to what this model needs; the losses and data loading are imported from it.
Run from the repo root. Rerunning the same --exp resumes from its latest checkpoint.
"""
import argparse
import os
import random
import time

import numpy as np
import torch
import utils.data
import utils.improc
import utils.saveload
from lightning_fabric import Fabric
from lightning_fabric.plugins.environments import LightningEnvironment
from tensorboardX import SummaryWriter

from ditalltracker.net import DiTAllTracker
from nets.alltracker import Net
from train_stage1 import forward_batch_sparse, get_parameter_names, get_sparse_dataset


def build_model(args):
    if args.dit == "none":
        model = Net(16)
        model.load_state_dict(torch.load("checkpoints/alltracker.pth", map_location="cpu")["model"])
        return model
    lora = "external/DiTracker/checkpoint/pytorch_lora_weights.safetensors" if args.dit == "released" else None
    model = DiTAllTracker("checkpoints/cogvideox-2b", lora)
    model.load_weights(torch.load("checkpoints/alltracker.pth", map_location="cpu")["model"])
    if args.dit == "released":
        model.dit.requires_grad_(False)
    return model


def fetch_optimizer(args, model):
    decay = {n for n in get_parameter_names(model, [torch.nn.LayerNorm]) if "bias" not in n}
    groups = {}
    for n, p in model.named_parameters():
        if p.requires_grad:
            new = "lora_" in n or "convc1_dit" in n  # everything else is pretrained
            groups.setdefault((1e-4 if new else 1e-5, args.wdecay if n in decay else 0.0), []).append(p)
    params = [{"params": ps, "lr": lr, "weight_decay": wd} for (lr, wd), ps in groups.items()]
    optimizer = torch.optim.AdamW(params)
    scheduler = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, [g["lr"] for g in params], args.max_steps + 100, pct_start=0.05, cycle_momentum=False)
    return optimizer, scheduler


def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def seed_worker(worker_id):
    seed = torch.initial_seed() % 2**32
    np.random.seed(seed + worker_id)
    random.seed(seed + worker_id)


def run(args):
    fabric = Fabric(devices="auto", strategy="ddp", accelerator="cuda", precision="bf16-mixed",
                    plugins=[LightningEnvironment()])  # start one process per GPU, whatever Slurm's task count
    fabric.launch()
    rank = fabric.global_rank
    seq_len = 56 if fabric.world_size == 2 and rank == 0 else 24  # 1 GPU: 24-frame clips only
    seed_everything(args.seed)

    model = build_model(args).cuda()
    optimizer, scheduler = fetch_optimizer(args, model)
    save_dir = f"checkpoints/ditalltracker/{args.exp}"
    global_step = 0
    if os.path.isdir(save_dir) and any(f.startswith("model-") for f in os.listdir(save_dir)):
        global_step = utils.saveload.load(fabric, save_dir, model, optimizer, scheduler, strict=False)
    model, optimizer = fabric.setup(model, optimizer, move_to_device=False)
    model.train()

    seed_everything(args.seed + rank + global_step)  # same clips for every variant; new clips after a resume
    dataset_args = argparse.Namespace(
        data_dir="data/alltracker", use_augs=True, random_seq_len=False, random_frame_rate=False,
        random_number_traj=False, shuffle_frames=False)
    dataset, _ = get_sparse_dataset(
        dataset_args, crop_size=(256, 384) if seq_len == 56 else (384, 512), N=256, T=seq_len,
        version="ce64/kublong" if seq_len == 56 else "kubric_au")
    loader = torch.utils.data.DataLoader(
        dataset, batch_size=1, shuffle=True, num_workers=args.num_workers, worker_init_fn=seed_worker,
        generator=torch.Generator().manual_seed(args.seed + rank + global_step),
        collate_fn=utils.data.collate_fn_train, drop_last=True)
    batches = iter(loader)

    writer = SummaryWriter(f"{save_dir}/tb_rank{rank}", max_queue=10, flush_secs=60)
    loss_args = argparse.Namespace(use_huber_loss=False)
    while global_step < args.max_steps:
        global_step += 1
        start = time.time()
        optimizer.zero_grad(set_to_none=True)
        sw = utils.improc.Summ_writer(
            writer=writer, global_step=global_step, log_freq=997, fps=8, scalar_freq=50, just_gif=True)

        gotit = [False]
        while not all(gotit):
            try:
                batch, gotit = next(batches)
            except StopIteration:
                batches = iter(loader)
                batch, gotit = next(batches)
        data_time = time.time() - start

        utils.data.dataclass_to_cuda_(batch)
        loss, metrics = forward_batch_sparse(batch, model, loss_args, sw, 3 if seq_len == 56 else 4)
        fabric.backward(loss)
        fabric.clip_gradients(model, optimizer, max_norm=1.0, error_if_nonfinite=False)
        optimizer.step()
        scheduler.step()

        for key, value in metrics.items():
            if key != "dname":
                sw.summ_scalar(f"train/{key}", value)
        if global_step % 10 == 0:
            print(f"{args.exp} step {global_step}/{args.max_steps} (rank {rank}); loss {loss.item():.3f}; "
                  f"data {data_time:.2f}s; total {time.time() - start:.2f}s; "
                  f"peak {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB", flush=True)
        if rank == 0 and (global_step % 500 == 0 or global_step == args.max_steps):
            utils.saveload.save(save_dir, model.module, optimizer, scheduler, global_step, keep_latest=2)
    writer.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exp", required=True, help="checkpoints go to checkpoints/ditalltracker/<exp>")
    parser.add_argument("--dit", choices=["lora", "released", "none"], default="lora",
                        help="lora: train a new LoRA; released: DiTracker's LoRA, frozen; none: AllTracker-only control")
    parser.add_argument("--max_steps", type=int, default=50000)
    parser.add_argument("--wdecay", type=float, default=0.0005)
    parser.add_argument("--num_workers", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    run(parser.parse_args())
