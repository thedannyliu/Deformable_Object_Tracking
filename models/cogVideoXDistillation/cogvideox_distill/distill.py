"""Distils the teacher's Q/K into a student, from cached teacher chunks, on one GPU within the 15.5 GB budget.

Stages:
  stem  TinyCog only: trains the CNN stem to reproduce the teacher's VAE latents (everything else is untouched).
  qk    trains the whole student on feature + match-distribution losses (losses.py), plus optional ground-truth
        matching on Kubric chunks (--w_gt) and, for TinyCog, a latent loss that keeps the stem anchored (--w_latent).

PyTorch is capped to the budget (common.cap_memory), so a configuration that would not fit a 16 GB GPU fails with
out-of-memory on any GPU. Checkpoints go to checkpoints/cogvideox_distill/<exp>/; a rerun resumes. Run from the repo root.
"""
import argparse
import time
import zlib
from pathlib import Path

import torch
import torch.nn.functional as F
from torch.utils.data import DataLoader

from cogvideox_distill.common import GIB, amp_dtype, cap_memory
from cogvideox_distill.data import CachedChunks, cache_files, collate
from cogvideox_distill.losses import distill_loss
from cogvideox_distill.metrics import fidelity
from cogvideox_distill.students import build_student, load_student, save_student


def student_config(args):
    if args.student == "tinycog":
        return {"keep": args.keep, "heads": args.heads}
    return {"width": args.width, "depth": args.depth, "n_heads": args.n_heads, "out_heads": len(args.heads)}


def split(files, val_share=50):
    """About 1 clip in `val_share` is held out for validation; chunks of one clip stay together."""
    is_val = [zlib.crc32(f.stem.rsplit("_", 1)[0].encode()) % val_share == 0 for f in files]
    return [f for f, v in zip(files, is_val) if not v], [f for f, v in zip(files, is_val) if v]


def param_groups(args, model):
    if args.stage == "stem":
        model.requires_grad_(False)
        model.stem.requires_grad_(True)
        return [{"params": list(model.stem.parameters()), "lr": args.lr}]
    # pretrained parts move slowly: TinyCog's teacher blocks, FastQK's AllTracker ConvNeXt
    pretrained = ("blocks.", "head.", "patch_embed.") if args.student == "tinycog" else ("cnn.",)
    groups = {True: [], False: []}
    for n, p in model.named_parameters():
        groups[n.startswith(pretrained)].append(p)
    return [{"params": groups[False], "lr": args.lr},
            {"params": groups[True], "lr": args.lr * args.pretrained_lr_scale}]


@torch.no_grad()
def validate(model, loader, dtype, max_batches=32):
    model.eval()
    scores = []
    for i, batch in enumerate(loader):
        if i == max_batches:
            break
        with torch.autocast("cuda", dtype):
            qk = model(batch["images"].cuda())
        scores.append(fidelity(qk, (batch["q"].cuda(), batch["k"].cuda())))
    model.train()
    return {k: sum(s[k] for s in scores) / len(scores) for k in scores[0]}


def main(args):
    context = cap_memory()
    torch.manual_seed(args.seed)
    dtype = amp_dtype()
    save_dir = Path("checkpoints/cogvideox_distill") / args.exp
    save_dir.mkdir(parents=True, exist_ok=True)

    model = load_student(args.init) if args.init else build_student(args.student, lora=args.lora,
                                                                    **student_config(args))
    model.cuda().train()
    model.grad_checkpointing = args.grad_checkpointing
    optimizer = torch.optim.AdamW(param_groups(args, model), weight_decay=args.wdecay)
    scheduler = torch.optim.lr_scheduler.OneCycleLR(
        optimizer, [g["lr"] for g in optimizer.param_groups], args.max_steps + 1, pct_start=0.05,
        cycle_momentum=False)
    scaler = torch.amp.GradScaler(enabled=dtype == torch.float16)
    step = 0
    if (save_dir / "last.pt").exists():
        state = torch.load(save_dir / "last.pt", map_location="cpu")
        for obj, key in ((model, "model"), (optimizer, "optimizer"), (scheduler, "scheduler"), (scaler, "scaler")):
            obj.load_state_dict(state[key])
        step = state["step"]
        print(f"resumed at step {step}", flush=True)

    train_files, val_files = split(cache_files(args.cache))
    print(f"{len(train_files)} training chunks, {len(val_files)} validation chunks; autocast {dtype}", flush=True)
    stem = args.stage == "stem"
    loader = DataLoader(CachedChunks(train_files, args.aug_prob, with_latents=stem or args.w_latent > 0),
                        batch_size=args.batch, shuffle=True, num_workers=args.num_workers, collate_fn=collate,
                        drop_last=True, persistent_workers=args.num_workers > 0,
                        generator=torch.Generator().manual_seed(args.seed + step))
    val_loader = None
    if val_files:
        val_loader = DataLoader(CachedChunks(val_files, aug_prob=0.0), batch_size=1, num_workers=2,
                                collate_fn=collate)

    batches = iter(loader)
    while step < args.max_steps:
        start = time.time()
        try:
            batch = next(batches)
        except StopIteration:
            batches = iter(loader)
            batch = next(batches)
        batch = {k: v.cuda(non_blocking=True) for k, v in batch.items()}
        with torch.autocast("cuda", dtype):
            if stem:
                loss = F.mse_loss(model.latents(batch["images"]).float(), batch["latents"].float())
                terms = {"latent": loss.item()}
            else:
                if args.w_latent > 0:
                    latents = model.latents(batch["images"])
                    qk = model.qk_from_latents(latents)
                else:
                    qk = model(batch["images"])
                loss, terms = distill_loss(
                    qk, (batch["q"], batch["k"]), w_feat=args.w_feat, w_match=args.w_match,
                    n_anchors=args.n_anchors, temperature=args.temperature,
                    trajs=batch.get("trajs"), visibs=batch.get("visibs"), w_gt=args.w_gt)
                if args.w_latent > 0:
                    terms["latent"] = F.mse_loss(latents.float(), batch["latents"].float())
                    loss = loss + args.w_latent * terms["latent"]
                    terms["latent"] = terms["latent"].item()
        optimizer.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.unscale_(optimizer)
        torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        scaler.step(optimizer)
        scaler.update()
        scheduler.step()
        step += 1

        if step % 10 == 0:
            peak = (context + torch.cuda.max_memory_reserved()) / GIB
            print(f"{args.exp} step {step}/{args.max_steps}; loss {loss.item():.4f} "
                  + " ".join(f"{k} {v:.4f}" for k, v in terms.items())
                  + f"; {time.time() - start:.2f} s/step; peak on device {peak:.2f} GiB", flush=True)
        if step % args.save_every == 0 or step == args.max_steps:
            torch.save({"model": model.state_dict(), "optimizer": optimizer.state_dict(),
                        "scheduler": scheduler.state_dict(), "scaler": scaler.state_dict(), "step": step},
                       save_dir / "last.pt")
            save_student(save_dir / f"student-{step:07d}.pt", args.student, model, student_config(args))
            if not stem and val_loader is not None:
                print(f"{args.exp} step {step} validation: " + " ".join(
                    f"{k} {v:.4f}" for k, v in validate(model, val_loader, dtype).items()), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--exp", required=True, help="checkpoints go to checkpoints/cogvideox_distill/<exp>")
    parser.add_argument("--student", choices=["tinycog", "fastqk"], required=True)
    parser.add_argument("--stage", choices=["stem", "qk"], default="qk")
    parser.add_argument("--cache", nargs="+", required=True, help="folders written by cache_teacher.py")
    parser.add_argument("--init", help="student checkpoint to start from (e.g. the stem stage's)")
    parser.add_argument("--lora", default="released", help="TinyCog's starting weights: same LoRA as the cache")
    parser.add_argument("--max_steps", type=int, default=20000)
    parser.add_argument("--batch", type=int, default=1, help="13-frame chunks per step")
    parser.add_argument("--lr", type=float, default=3e-4)
    parser.add_argument("--pretrained_lr_scale", type=float, default=0.1)
    parser.add_argument("--wdecay", type=float, default=0.01)
    parser.add_argument("--w_feat", type=float, default=1.0)
    parser.add_argument("--w_match", type=float, default=1.0)
    parser.add_argument("--w_gt", type=float, default=0.0, help="ground-truth matching loss, Kubric chunks only")
    parser.add_argument("--w_latent", type=float, default=0.0, help="TinyCog: keep the stem close to the VAE")
    parser.add_argument("--n_anchors", type=int, default=512)
    parser.add_argument("--temperature", type=float, default=1.0)
    parser.add_argument("--aug_prob", type=float, default=0.5)
    parser.add_argument("--heads", type=int, nargs="+", default=[2], help="must match the cache")
    parser.add_argument("--keep", type=int, nargs="+", default=[0, 3, 6, 9, 12, 15], help="TinyCog blocks")
    parser.add_argument("--width", type=int, default=384, help="FastQK")
    parser.add_argument("--depth", type=int, default=4, help="FastQK")
    parser.add_argument("--n_heads", type=int, default=6, help="FastQK")
    parser.add_argument("--no_grad_checkpointing", dest="grad_checkpointing", action="store_false")
    parser.add_argument("--save_every", type=int, default=1000)
    parser.add_argument("--num_workers", type=int, default=6)
    parser.add_argument("--seed", type=int, default=0)
    main(parser.parse_args())
