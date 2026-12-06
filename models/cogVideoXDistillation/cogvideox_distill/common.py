"""Shared constants and helpers: the memory budget, the autocast dtype, and DiTracker-style chunking."""
import time

import torch

# The limit is "15.5 GB". It is read as decimal GB (14.4 GiB), the stricter of the two readings, and it covers
# everything the process holds on the GPU: the CUDA context plus PyTorch's reserved (not just allocated) memory.
BUDGET_BYTES = 15.5e9
GIB = 2**30
CHUNK = 12  # frames per pass besides the prepended frame 0, as in DiTallTracker (13 latent frames, as CogVideoX-2B)


def amp_dtype():
    """bf16 needs Ampere or newer. V100 and T4 (common 16 GB cards) get fp16, which CogVideoX-2B was trained in."""
    return torch.bfloat16 if torch.cuda.get_device_capability()[0] >= 8 else torch.float16


def cap_memory(budget=BUDGET_BYTES):
    """Makes PyTorch raise out-of-memory instead of using more than the budget (minus the CUDA context)."""
    torch.cuda.init()
    free, total = torch.cuda.mem_get_info()
    context = total - free - torch.cuda.memory_reserved()
    torch.cuda.set_per_process_memory_fraction(max(0.0, min(1.0, (budget - context) / total)))
    return context


class MemoryMeter:
    """Peak GPU memory of a block of code, including the CUDA context, and its wall time."""

    def __enter__(self):
        torch.cuda.synchronize()
        free, total = torch.cuda.mem_get_info()
        self.context = total - free - torch.cuda.memory_reserved()
        torch.cuda.reset_peak_memory_stats()
        self.start = time.time()
        return self

    def __exit__(self, *exc):
        torch.cuda.synchronize()
        self.seconds = time.time() - self.start
        self.allocated = torch.cuda.max_memory_allocated()
        self.device = self.context + torch.cuda.max_memory_reserved()

    @property
    def fits(self):
        return self.device <= BUDGET_BYTES

    def __str__(self):
        return (f"{self.seconds:.2f} s; peak allocated {self.allocated / GIB:.2f} GiB; "
                f"peak on device {self.device / GIB:.2f} GiB (budget {BUDGET_BYTES / GIB:.2f}): "
                f"{'fits' if self.fits else 'OVER BUDGET'}")


def chunks(T, chunk=CHUNK):
    """Frame indices of each pass: global frame 0, then up to `chunk` frames (DiTallTracker's net.py)."""
    return [[0, *range(t, min(t + chunk, T))] for t in range(0, T, chunk)]


def chunked_qk(extractor, images, chunk=CHUNK):
    """Runs an extractor over a whole video in DiTracker's chunks and drops the prepended frame 0 of each.

    images: B,T,3,H,W in [0,1]. extractor(images) returns [Q, K], each B,t,C,h,w. Returns Q and K for all T frames.
    """
    qs, ks = [], []
    for idx in chunks(images.shape[1], chunk):
        q, k = extractor(images[:, idx])
        qs.append(q[:, 1:])
        ks.append(k[:, 1:])
    return torch.cat(qs, dim=1), torch.cat(ks, dim=1)
