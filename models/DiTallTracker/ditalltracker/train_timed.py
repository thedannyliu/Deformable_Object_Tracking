"""Fine-tune DiTAllTracker for a fixed wall-clock budget, with the learning-rate schedule sized to fit it.

A copy of train_ditalltracker.py with two changes:
  * every GPU trains on 24-frame Kubric clips at 384x512 (no 56-frame clips), so N GPUs give a batch of N;
  * --hours replaces --max_steps: after the model is set up, the script times a few training steps (without
    updating weights) and sets max_steps, and with it the one-cycle LR schedule, to end inside the budget.
The step count is saved in checkpoints/ditalltracker/<exp>/schedule.txt, so a resubmitted job resumes on the same
schedule instead of choosing a new one. Run from the repo root.
"""
import argparse
import os
import random
import time

START = time.time()  # the budget counts from here, so model loading is included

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

BENCH_WARMUP, BENCH_STEPS = 5, 20
SAFETY = 0.95  # leave 5% of the remaining time for checkpoint saves, logging and step-time drift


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
    return torch.optim.AdamW(params)


def fetch_scheduler(optimizer, max_steps):
    # The cycle ends exactly at max_steps: warm up for 5% of the steps, then anneal to ~0 at the last step.
    return torch.optim.lr_scheduler.OneCycleLR(
        optimizer, [g["lr"] for g in optimizer.param_groups], max_steps + 1, pct_start=0.05, cycle_momentum=False)


def seed_everything(seed):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def seed_worker(worker_id):
    seed = torch.initial_seed() % 2**32
    np.random.seed(seed + worker_id)
    random.seed(seed + worker_id)


def next_batch(batches, loader):
    gotit = [False]
    while not all(gotit):
        try:
            batch, gotit = next(batches)
        except StopIteration:
            batches = iter(loader)
            batch, gotit = next(batches)
    utils.data.dataclass_to_cuda_(batch)
    return batch, batches


def time_steps(fabric, model, optimizer, batches, loader, loss_args):
    """Seconds per training step: forward + backward + gradient sync, with no weight update."""
    for i in range(BENCH_WARMUP + BENCH_STEPS):
        if i == BENCH_WARMUP:
            torch.cuda.synchronize()
            t0 = time.time()
        optimizer.zero_grad(set_to_none=True)
        batch, batches = next_batch(batches, loader)
        loss, _ = forward_batch_sparse(batch, model, loss_args, None, 4)
        fabric.backward(loss)
    torch.cuda.synchronize()
    optimizer.zero_grad(set_to_none=True)
    return (time.time() - t0) / BENCH_STEPS, batches


def run(args):
    fabric = Fabric(devices="auto", strategy="ddp", accelerator="cuda", precision="bf16-mixed",
                    plugins=[LightningEnvironment()])  # start one process per GPU, whatever Slurm's task count
    fabric.launch()
    rank = fabric.global_rank
    seed_everything(args.seed)

    model = build_model(args).cuda()
    optimizer = fetch_optimizer(args, model)
    save_dir = f"checkpoints/ditalltracker/{args.exp}"
    schedule_file = f"{save_dir}/schedule.txt"
    resuming = os.path.isdir(save_dir) and any(f.startswith("model-") for f in os.listdir(save_dir))
    model, optimizer = fabric.setup(model, optimizer, move_to_device=False)
    model.train()

    dataset_args = argparse.Namespace(
        data_dir="data/alltracker", use_augs=True, random_seq_len=False, random_frame_rate=False,
        random_number_traj=False, shuffle_frames=False)
    dataset, _ = get_sparse_dataset(dataset_args, crop_size=(384, 512), N=256, T=24, version="kubric_au")
    loss_args = argparse.Namespace(use_huber_loss=False)

    if resuming:
        with open(schedule_file) as f:
            max_steps = int(f.read())
        print(f"resuming on the saved schedule: {max_steps} steps", flush=True)
    else:
        seed_everything(args.seed + rank + 10**6)  # benchmark clips are separate from training clips
        loader = torch.utils.data.DataLoader(
            dataset, batch_size=1, shuffle=True, num_workers=args.num_workers, worker_init_fn=seed_worker,
            collate_fn=utils.data.collate_fn_train, drop_last=True)
        step_time, _ = time_steps(fabric, model, optimizer, iter(loader), loader, loss_args)
        remaining = args.hours * 3600 - (time.time() - START)
        # Each rank's START differs (later ranks are spawned after rank 0 starts), so only rank 0's count is used:
        # every rank must run the same number of steps on the same LR schedule.
        max_steps = fabric.broadcast(int(remaining * SAFETY / step_time), src=0)
        print(f"benchmark: {step_time:.2f} s/step; peak {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB; "
              f"{remaining / 3600:.2f} h left -> {max_steps} steps", flush=True)
        if max_steps < 1:
            raise SystemExit("--hours is too short to fit a single training step")
        if rank == 0:
            os.makedirs(save_dir, exist_ok=True)
            with open(schedule_file, "w") as f:
                f.write(str(max_steps))
        del loader

    scheduler = fetch_scheduler(optimizer, max_steps)
    global_step = 0
    if resuming:
        global_step = utils.saveload.load(fabric, save_dir, model.module, optimizer, scheduler, strict=False)

    seed_everything(args.seed + rank + global_step)  # different clips on each GPU; new clips after a resume
    loader = torch.utils.data.DataLoader(
        dataset, batch_size=1, shuffle=True, num_workers=args.num_workers, worker_init_fn=seed_worker,
        generator=torch.Generator().manual_seed(args.seed + rank + global_step),
        collate_fn=utils.data.collate_fn_train, drop_last=True)
    batches = iter(loader)

    writer = SummaryWriter(f"{save_dir}/tb_rank{rank}", max_queue=10, flush_secs=60)
    while global_step < max_steps:
        global_step += 1
        start = time.time()
        optimizer.zero_grad(set_to_none=True)
        sw = utils.improc.Summ_writer(
            writer=writer, global_step=global_step, log_freq=997, fps=8, scalar_freq=50, just_gif=True)

        batch, batches = next_batch(batches, loader)
        data_time = time.time() - start
        loss, metrics = forward_batch_sparse(batch, model, loss_args, sw, 4)
        fabric.backward(loss)
        fabric.clip_gradients(model, optimizer, max_norm=1.0, error_if_nonfinite=False)
        optimizer.step()
        scheduler.step()

        for key, value in metrics.items():
            if key != "dname":
                sw.summ_scalar(f"train/{key}", value)
        sw.summ_scalar("train/lr_new", max(scheduler.get_last_lr()))  # LoRA + fusion layers (peak 1e-4)
        if global_step % 10 == 0:
            print(f"{args.exp} step {global_step}/{max_steps} (rank {rank}); loss {loss.item():.3f}; "
                  f"data {data_time:.2f}s; total {time.time() - start:.2f}s; "
                  f"elapsed {(time.time() - START) / 3600:.2f} h; "
                  f"peak {torch.cuda.max_memory_allocated() / 2**30:.1f} GiB", flush=True)
        if rank == 0 and (global_step % 500 == 0 or global_step == max_steps):
            utils.saveload.save(save_dir, model.module, optimizer, scheduler, global_step, keep_latest=2)
    writer.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exp", required=True, help="checkpoints go to checkpoints/ditalltracker/<exp>")
    parser.add_argument("--dit", choices=["lora", "released", "none"], default="lora",
                        help="lora: train a new LoRA; released: DiTracker's LoRA, frozen; none: AllTracker-only control")
    parser.add_argument("--hours", type=float, required=True, help="wall-clock budget for the whole run")
    parser.add_argument("--wdecay", type=float, default=0.0005)
    parser.add_argument("--num_workers", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    run(parser.parse_args())
