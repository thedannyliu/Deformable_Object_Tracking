"""Fine-tune DiTAllTracker on a percentage of CoTracker3's Kubric videos, for a fixed wall-clock budget.

A copy of train_timed.py (24-frame clips at 384x512 on every GPU; the step count is timed to end inside --hours),
with these changes:
  * as in the quick_dit experiment (train_ditalltracker.py --dit released), CogVideoX-2B carries DiTracker's released
    LoRA and stays frozen; only AllTracker's weights and the zero-initialised 1x1 conv on the DiT cost train;
  * AllTracker's weights come from --init_ckpt (default: the released full-mix AllTracker, checkpoints/alltracker.pth),
    with a new optimiser and schedule;
  * the data is the first --data_pct percent of a fixed shuffle of CoTracker3 Kubric (datasets/cotracker_kubric_dataset.py).
    The last 10% is held out for validation (eval_ditalltracker.py --data kubric_val), so --data_pct is at most 90,
    and each subset contains the smaller ones;
  * the peak learning rate and the schedule come from --lr/--schedule, or from --hparams, the JSON that
    training/hyperparameter_tuning/lr_search.sh writes (flags given on the command line still win).
The run's settings and step count are saved in checkpoints/ditalltracker/<exp>/run.json, so a resubmitted job resumes on
the same schedule. Run from the repo root.
"""
import argparse
import json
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

from datasets.cotracker_kubric_dataset import DATA_ROOT, CoTrackerKubricDataset, split_videos
from ditalltracker.net import DiTAllTracker
from train_stage1 import forward_batch_sparse, get_parameter_names

BENCH_WARMUP, BENCH_STEPS = 5, 20
SAFETY = 0.95  # leave 5% of the remaining time for checkpoint saves, logging and step-time drift
DEFAULT_INIT = "checkpoints/alltracker.pth"
RELEASED_LORA = "external/DiTracker/checkpoint/pytorch_lora_weights.safetensors"
PRETRAINED_LR_RATIO = 0.1  # AllTracker's layers train at lr/10, as in quick_dit (1e-4 the 1x1 conv, 1e-5 the rest)
WARMUP = 0.05  # fraction of the steps spent warming up, for every schedule
RUN_KEYS = ("init_ckpt", "data_pct", "lr", "schedule")  # a resumed run must match these


def build_model(init_ckpt):
    """CogVideoX-2B with DiTracker's released LoRA, frozen, and AllTracker's weights from init_ckpt.

    AllTracker weights leave the 1x1 conv at zero, so training starts out as AllTracker. A DiTAllTracker checkpoint
    also sets the 1x1 conv, and its LoRA (this experiment's checkpoints hold the released one) replaces the released one.
    """
    state = torch.load(init_ckpt, map_location="cpu")
    state = state.get("model", state)
    model = DiTAllTracker("checkpoints/cogvideox-2b", RELEASED_LORA)
    model.load_weights(state)
    model.dit.requires_grad_(False)
    return model


def fetch_optimizer(args, model):
    decay = {n for n in get_parameter_names(model, [torch.nn.LayerNorm]) if "bias" not in n}
    groups = {}
    for n, p in model.named_parameters():
        if p.requires_grad:
            lr = args.lr if "convc1_dit" in n else args.lr * PRETRAINED_LR_RATIO  # the 1x1 conv is new
            groups.setdefault((lr, args.wdecay if n in decay else 0.0), []).append(p)
    params = [{"params": ps, "lr": lr, "weight_decay": wd} for (lr, wd), ps in groups.items()]
    return torch.optim.AdamW(params)


def fetch_scheduler(optimizer, max_steps, schedule):
    """All schedules warm up for the first 5% of the steps; then
    onecycle: cosine anneal to ~0 at the last step (lora_8h's schedule); linear: straight down to 0; constant: flat."""
    if schedule == "onecycle":
        return torch.optim.lr_scheduler.OneCycleLR(
            optimizer, [g["lr"] for g in optimizer.param_groups], max_steps + 1, pct_start=WARMUP,
            cycle_momentum=False)
    warmup = max(1, round(WARMUP * max_steps))

    def factor(step):
        if step < warmup:
            return (step + 1) / warmup
        return 1.0 if schedule == "constant" else max(0.0, (max_steps - step) / max(1, max_steps - warmup))

    return torch.optim.lr_scheduler.LambdaLR(optimizer, factor)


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

    save_dir = f"checkpoints/ditalltracker/{args.exp}"
    run_file = f"{save_dir}/run.json"
    resuming = os.path.isdir(save_dir) and any(f.startswith("model-") for f in os.listdir(save_dir))
    if resuming:
        with open(run_file) as f:
            saved = json.load(f)
        changed = {k: (saved[k], getattr(args, k)) for k in RUN_KEYS if saved[k] != getattr(args, k)}
        if changed:
            raise SystemExit(f"{save_dir} was started with other settings (saved, now): {changed}; use a new --exp")

    model = build_model(args.init_ckpt).cuda()
    optimizer = fetch_optimizer(args, model)
    model, optimizer = fabric.setup(model, optimizer, move_to_device=False)
    model.train()

    train_videos, _ = split_videos(args.data_dir, args.data_pct)
    dataset = CoTrackerKubricDataset(args.data_dir, train_videos, crop_size=(384, 512), seq_len=24,
                                     traj_per_sample=256, use_augs=True, only_first=True)
    loss_args = argparse.Namespace(use_huber_loss=False)
    print(f"lr {args.lr:g} ({args.schedule}); {len(train_videos)} videos ({args.data_pct}%); "
          f"init {args.init_ckpt}", flush=True)

    if resuming:
        max_steps = saved["max_steps"]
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
            with open(run_file, "w") as f:
                json.dump({**{k: getattr(args, k) for k in RUN_KEYS}, "max_steps": max_steps,
                           "step_time": step_time, "gpus": fabric.world_size,
                           "train_videos": [os.path.basename(v) for v in train_videos]}, f, indent=1)
        del loader

    scheduler = fetch_scheduler(optimizer, max_steps, args.schedule)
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
        sw.summ_scalar("train/lr_new", max(scheduler.get_last_lr()))  # the 1x1 conv (peak --lr)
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
    parser.add_argument("--init_ckpt", default=DEFAULT_INIT,
                        help="AllTracker weights to start from, or a checkpoint of this experiment")
    parser.add_argument("--data_pct", type=int, required=True, help="percent of CoTracker3 Kubric to train on (<= 90)")
    parser.add_argument("--data_dir", default=DATA_ROOT)
    parser.add_argument("--hours", type=float, required=True, help="wall-clock budget for the whole run")
    parser.add_argument("--hparams", help="JSON with lr and schedule, from the LR search")
    parser.add_argument("--lr", type=float, default=1e-4, help="peak LR of the 1x1 conv; AllTracker's layers get a tenth")
    parser.add_argument("--schedule", choices=["onecycle", "linear", "constant"], default="onecycle")
    parser.add_argument("--wdecay", type=float, default=0.0005)
    parser.add_argument("--num_workers", type=int, default=6)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    if args.hparams:
        with open(args.hparams) as f:
            best = json.load(f)
        if best.get("init_ckpt") != args.init_ckpt:
            print(f"warning: {args.hparams} was searched from {best.get('init_ckpt')}, not {args.init_ckpt}")
        parser.set_defaults(lr=best["lr"], schedule=best["schedule"])
        args = parser.parse_args()
    run(args)
