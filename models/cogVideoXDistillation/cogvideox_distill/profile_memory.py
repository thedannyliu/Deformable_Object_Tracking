"""Peak GPU memory (CUDA context included) and time, against the 15.5 GB budget. Run from the repo root:

    P=models/cogVideoXDistillation/cogvideox_distill/profile_memory.py
    python $P --extract teacher <student.pt>      # Q/K for a 24-frame 384x512 clip
    python $P --track teacher <student.pt>        # the whole DiTallTracker forward pass with that extractor
    python $P --train tinycog fastqk              # one distillation step of a new student
    python $P --check_tinycog                     # TinyCog with all 17 blocks and the VAE reproduces the teacher

PyTorch is capped to the budget, so "OVER BUDGET" shows up as an out-of-memory error.
"""
import argparse

import torch

from cogvideox_distill.common import GIB, MemoryMeter, amp_dtype, cap_memory, chunked_qk
from cogvideox_distill.extractors import FeatureAllTracker, load_extractor
from cogvideox_distill.losses import distill_loss
from cogvideox_distill.metrics import fidelity
from cogvideox_distill.students import TinyCog, build_student
from cogvideox_distill.teacher import Teacher


def report(name, fn):
    try:
        with MemoryMeter() as meter:
            fn()
        print(f"{name}: {meter}", flush=True)
    except torch.OutOfMemoryError:
        print(f"{name}: out of memory within the budget", flush=True)
    torch.cuda.empty_cache()


def video(args):
    return torch.rand(1, args.frames, 3, *args.size, device="cuda")


@torch.no_grad()
def extract(args, spec):
    extractor = load_extractor(spec).cuda()
    x = video(args)
    chunked_qk(extractor, x)  # warm-up
    report(f"extract {spec} ({args.frames} frames)", lambda: chunked_qk(extractor, x))


@torch.no_grad()
def track(args, spec):
    model = FeatureAllTracker(load_extractor(spec)).cuda().eval()
    x = video(args) * 255  # AllTracker takes 0-255 and normalises itself
    report(f"track {spec} ({args.frames} frames, 4 iters)", lambda: model(x, iters=4, is_training=False))


def train_step(args, name):
    torch.cuda.reset_peak_memory_stats()
    model = build_student(name).cuda().train()
    model.grad_checkpointing = True
    optimizer = torch.optim.AdamW(model.parameters(), lr=1e-5)
    scaler = torch.amp.GradScaler(enabled=amp_dtype() == torch.float16)
    n = sum(p.numel() for p in model.parameters()) / 1e6
    x = torch.rand(args.batch, 13, 3, *args.size, device="cuda")
    h, w = args.size[0] // 16, args.size[1] // 16
    target = [torch.randn(args.batch, 13, 64, h, w, device="cuda", dtype=torch.float16) for _ in range(2)]

    def step():
        with torch.autocast("cuda", amp_dtype()):
            loss, _ = distill_loss(model(x), target)
        optimizer.zero_grad(set_to_none=True)
        scaler.scale(loss).backward()
        scaler.step(optimizer)
        scaler.update()

    step()  # creates the optimizer state
    report(f"train {name} ({n:.0f}M parameters, batch {args.batch} x 13 frames)", step)


@torch.no_grad()
def check_tinycog(args):
    """With every block 0-16 kept and the teacher's latents in place of the stem, TinyCog must equal the teacher."""
    teacher = Teacher().cuda()
    x = torch.rand(1, 13, 3, *args.size, device="cuda")
    latents = teacher.latents(x)
    reference = teacher.qk_from_latents(latents)
    del teacher
    torch.cuda.empty_cache()
    student = TinyCog.from_teacher_weights("checkpoints/cogvideox-2b", "released", keep=list(range(17))).cuda()
    with torch.autocast("cuda", amp_dtype()):
        out = student.qk_from_latents(latents.float())
    print("TinyCog(all blocks) vs teacher:", fidelity(out, reference), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--extract", nargs="*", default=[], help="teacher, teacher:<lora>, or student checkpoints")
    parser.add_argument("--track", nargs="*", default=[], help="same, inside DiTallTracker")
    parser.add_argument("--train", nargs="*", default=[], choices=["tinycog", "fastqk"])
    parser.add_argument("--check_tinycog", action="store_true")
    parser.add_argument("--frames", type=int, default=24)
    parser.add_argument("--batch", type=int, default=1)
    parser.add_argument("--size", type=int, nargs=2, default=[384, 512])
    args = parser.parse_args()

    context = cap_memory()
    print(f"{torch.cuda.get_device_name()}; CUDA context {context / GIB:.2f} GiB; autocast {amp_dtype()}", flush=True)
    if args.check_tinycog:
        check_tinycog(args)
    for spec in args.extract:
        extract(args, spec)
    for spec in args.track:
        track(args, spec)
    for name in args.train:
        train_step(args, name)
