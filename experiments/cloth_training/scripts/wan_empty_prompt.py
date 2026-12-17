"""Build the reusable empty WAN prompt on CPU from the pinned upstream weights."""
import argparse
from pathlib import Path

import torch
from huggingface_hub import snapshot_download
from safetensors.torch import save_file
from transformers import AutoTokenizer, UMT5EncoderModel

REPO = "Wan-AI/Wan2.1-T2V-1.3B-Diffusers"
REVISION = "0fad780a534b6463e45facd96134c9f345acfa5b"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache-dir", required=True, help="Node-local storage for the text encoder")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    root = Path(snapshot_download(REPO, revision=REVISION, cache_dir=args.cache_dir,
                                  allow_patterns=["text_encoder/*", "tokenizer/*"]))
    tokenizer = AutoTokenizer.from_pretrained(root / "tokenizer")
    tokens = tokenizer([""], return_tensors="pt")
    encoder = UMT5EncoderModel.from_pretrained(root / "text_encoder", torch_dtype=torch.float32,
                                               low_cpu_mem_usage=True).eval()
    with torch.inference_mode():
        embedding = encoder(**tokens).last_hidden_state
        padded = torch.nn.functional.pad(embedding, (0, 0, 0, 512 - embedding.shape[1]))
    save_file({"empty_prompt": padded}, args.output, metadata={"revision": REVISION, "prompt": ""})


if __name__ == "__main__":
    main()
