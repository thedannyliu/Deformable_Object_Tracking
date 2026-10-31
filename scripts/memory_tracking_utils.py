"""Frame schedules and exact query sampling for released memory trackers."""
import numpy as np


def observation_frames(total, query_frame, schedule, sparse_frames=None):
    if not 0 <= query_frame < total:
        raise ValueError('Query outside video')
    if schedule == 'native':
        return np.arange(query_frame, total, dtype=int)
    if schedule != 'chat_sparse' or sparse_frames is None:
        raise ValueError('Unknown/missing observation schedule')
    frames = [query_frame] + list(sparse_frames)
    if any(not isinstance(t, (int, np.integer)) for t in frames):
        raise ValueError('Frame indices must be integers')
    if frames != sorted(set(frames)) or frames[-1] >= total or any(t < query_frame for t in frames):
        raise ValueError('Schedule must be strictly increasing and post-query')
    return np.asarray(frames, dtype=int)


def expand_to_source(values, frames, total, fill=np.nan):
    values = np.asarray(values)
    if len(values) != len(frames):
        raise ValueError('Observation/output length mismatch')
    dtype = values.dtype if np.issubdtype(values.dtype, np.floating) or isinstance(fill, bool) else float
    output = np.full((total, *values.shape[1:]), fill, dtype=dtype)
    output[frames] = values
    return output


def sample_dense(field, uv):
    """Bilinear sample B,C,H,W at exact integer-center x,y query coordinates."""
    import torch
    import torch.nn.functional as F
    B,C,H,W = field.shape
    uv = torch.as_tensor(uv, device=field.device, dtype=field.dtype)
    grid = (2 * uv / uv.new_tensor([W-1,H-1]) - 1)[None,:,None,:].expand(B,-1,-1,-1)
    return F.grid_sample(field, grid, align_corners=True, padding_mode='zeros').squeeze(-1).transpose(1,2)


def spatial_correlation_reference(left, right, patch_size):
    """Explicit reference for sampler(kernel1,stride1,dilation1,padding0)."""
    import torch.nn.functional as F
    B,C,H,W = left.shape
    if patch_size % 2 != 1 or right.shape != left.shape:
        raise ValueError('Require equal maps and an odd patch size')
    patches = F.unfold(right, kernel_size=patch_size, padding=patch_size//2).view(B,C,patch_size**2,H,W)
    return (left.unsqueeze(2)*patches).sum(1).view(B,patch_size,patch_size,H,W)
