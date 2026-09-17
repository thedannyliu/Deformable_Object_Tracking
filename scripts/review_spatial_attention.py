"""Execute SpatialTrackerV2 attention instead of silently skipping unsupported FP32 Flash."""
import torch
import torch.nn.functional as F

def install():
    from models.SpaTrackV2.models.tracker3D.co_tracker.utils import Attention
    original=Attention.forward
    calls={'executed':0}
    def forward(self,x,context=None,attn_bias=None,flash=True):
        B,N,_=x.shape;ctx=x if context is None else context;M=ctx.shape[1];h=self.heads;d=self.inner_dim//h
        q=self.to_q(x).reshape(B,N,h,d).permute(0,2,1,3)
        k,v=self.to_kv(ctx).chunk(2,dim=-1);k=k.reshape(B,M,h,d).permute(0,2,1,3);v=v.reshape(B,M,h,d).permute(0,2,1,3)
        # Default SDPA backend selection supports FP32. Errors propagate: no silent bypass.
        out=F.scaled_dot_product_attention(q,k,v,attn_mask=attn_bias,dropout_p=0.,scale=self.scale).transpose(1,2).reshape(B,N,self.inner_dim)
        calls['executed']+=1
        return self.to_out(out.to(self.to_out.bias.dtype))
    torch.manual_seed(42);module=Attention(query_dim=96,context_dim=96,num_heads=4,dim_head=24).cuda().eval();x=torch.randn(2,73,96,device='cuda');c=torch.randn(2,97,96,device='cuda')
    with torch.inference_mode():
        expected=original(module,x,c,flash=False);actual=forward(module,x,c)
        error=float((expected-actual).abs().max());torch.testing.assert_close(expected,actual,atol=1e-5,rtol=1e-4)
    Attention.forward=forward;calls['executed']=0
    return dict(backend='PyTorch SDPA with default FP32-compatible backend selection; errors propagate',manual_attention_parity_max_abs=error,calls=calls)
