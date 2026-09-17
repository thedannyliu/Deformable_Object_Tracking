"""Exact memory-efficient SDPA backend for V100; no window/attention truncation."""
import torch
import torch.nn.functional as F

def install():
    import xformers.ops as xops
    original=F.scaled_dot_product_attention
    def efficient(q,k,v,attn_mask=None,dropout_p=0.,is_causal=False,scale=None,enable_gqa=False):
        if q.is_cuda and q.ndim==4 and attn_mask is None and not is_causal and not enable_gqa:
            if torch.is_autocast_enabled('cuda'):
                dtype=torch.get_autocast_dtype('cuda');q,k,v=(t.to(dtype) for t in (q,k,v))
            return xops.memory_efficient_attention(q.transpose(1,2),k.transpose(1,2),v.transpose(1,2),p=dropout_p,scale=scale).transpose(1,2)
        return original(q,k,v,attn_mask=attn_mask,dropout_p=dropout_p,is_causal=is_causal,scale=scale,enable_gqa=enable_gqa)
    generator=torch.Generator(device='cuda').manual_seed(42)
    q=torch.randn((1,4,73,64),device='cuda',dtype=torch.float16,generator=generator);k=torch.randn((1,4,97,64),device='cuda',dtype=torch.float16,generator=generator);v=torch.randn((1,4,97,64),device='cuda',dtype=torch.float16,generator=generator)
    a=original(q,k,v);b=efficient(q,k,v);error=float((a-b).abs().max());torch.testing.assert_close(a,b,atol=.002,rtol=.002)
    F.scaled_dot_product_attention=efficient
    return dict(backend='xformers memory_efficient_attention; exact full attention, no token truncation',smoke_max_abs_error=error)
