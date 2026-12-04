"""Download DiTallTracker weights and data. Skips anything already present.

Run from the repo root inside the `ditalltracker` env (normally via download.sbatch):
    python models/DiTallTracker/scripts/download.py --what weights cogvideox kubric24 kubric64 davis

Layout written (all paths git-ignored):
    checkpoints/alltracker.pth, checkpoints/alltracker_kub.pth   released AllTracker (full mix / Kubric-only)
    checkpoints/cogvideox-2b/                                    CogVideoX-2B (~14 GB)
    data/alltracker/kubric_au/                                   24-frame Kubric (~8 GB archive)
    data/alltracker/ce64/kublong/                                56-frame Kubric (~27 GB archive)
    data/tapvid_davis/tapvid_davis.pkl                           TAP-Vid-DAVIS
"""
import argparse
import os
import shutil
import subprocess
import urllib.request
import zipfile
from pathlib import Path

from huggingface_hub import hf_hub_download, snapshot_download

ALLTRACKER_REPO = "aharley/alltracker"
ALLTRACKER_DATA_REPO = "aharley/alltracker_data"
COGVIDEOX_REPO = "zai-org/CogVideoX-2b"  # formerly THUDM/CogVideoX-2b
DAVIS_URL = "https://storage.googleapis.com/dm-tapnet/tapvid_davis.zip"


def extract_tar(archive: Path, dest: Path, keep: bool):
    print(f"extracting {archive} -> {dest}", flush=True)
    subprocess.run(["tar", "xzf", str(archive), "-C", str(dest)], check=True)
    if not keep:
        archive.unlink()


def weights(ckpt_dir: Path, **_):
    for name in ["alltracker.pth", "alltracker_kub.pth"]:
        if (ckpt_dir / name).exists():
            print(f"have {ckpt_dir / name}")
            continue
        hf_hub_download(ALLTRACKER_REPO, name, local_dir=ckpt_dir)


def cogvideox(ckpt_dir: Path, **_):
    dest = ckpt_dir / "cogvideox-2b"
    if (dest / "transformer" / "diffusion_pytorch_model.safetensors").exists():
        print(f"have {dest}")
        return
    snapshot_download(COGVIDEOX_REPO, local_dir=dest)


def kubric24(data_dir: Path, keep: bool, **_):
    dest = data_dir / "alltracker"
    if (dest / "kubric_au").is_dir():
        print(f"have {dest / 'kubric_au'}")
        return
    archive = Path(hf_hub_download(ALLTRACKER_DATA_REPO, "kubric_au.tar.gz", repo_type="dataset", local_dir=dest))
    extract_tar(archive, dest, keep)


def kubric64(data_dir: Path, keep: bool, **_):
    dest = data_dir / "alltracker"
    if (dest / "ce64" / "kublong").is_dir():
        print(f"have {dest / 'ce64' / 'kublong'}")
        return
    parts = [Path(hf_hub_download(ALLTRACKER_DATA_REPO, f"ce64_kub_{s}", repo_type="dataset", local_dir=dest))
             for s in ["aa", "ab", "ac"]]
    archive = dest / "ce64_kub.tar.gz"
    print(f"concatenating {len(parts)} parts -> {archive}", flush=True)
    with open(archive, "wb") as out:
        for p in parts:
            with open(p, "rb") as f:
                shutil.copyfileobj(f, out, length=64 << 20)
    if not keep:
        for p in parts:
            p.unlink()
    extract_tar(archive, dest, keep)


def davis(data_dir: Path, keep: bool, **_):
    if (data_dir / "tapvid_davis" / "tapvid_davis.pkl").exists():
        print(f"have {data_dir / 'tapvid_davis'}")
        return
    archive = data_dir / "tapvid_davis.zip"
    print(f"downloading {DAVIS_URL}", flush=True)
    urllib.request.urlretrieve(DAVIS_URL, archive)
    with zipfile.ZipFile(archive) as z:
        z.extractall(data_dir)
    if not keep:
        archive.unlink()


STEPS = {"weights": weights, "cogvideox": cogvideox, "kubric24": kubric24, "kubric64": kubric64, "davis": davis}


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--what", nargs="+", choices=list(STEPS), default=list(STEPS))
    p.add_argument("--ckpt_dir", type=Path, default=Path("checkpoints"))
    p.add_argument("--data_dir", type=Path, default=Path("data"))
    p.add_argument("--keep_archives", action="store_true", help="keep .tar.gz/.zip files after extracting")
    a = p.parse_args()
    a.ckpt_dir.mkdir(parents=True, exist_ok=True)
    (a.data_dir / "alltracker").mkdir(parents=True, exist_ok=True)
    os.environ.setdefault("HF_HUB_ENABLE_HF_TRANSFER", "1")
    for name in a.what:
        print(f"== {name}", flush=True)
        STEPS[name](ckpt_dir=a.ckpt_dir, data_dir=a.data_dir, keep=a.keep_archives)

    expected = {
        "weights": a.ckpt_dir / "alltracker.pth",
        "cogvideox": a.ckpt_dir / "cogvideox-2b" / "transformer",
        "kubric24": a.data_dir / "alltracker" / "kubric_au",
        "kubric64": a.data_dir / "alltracker" / "ce64" / "kublong",
        "davis": a.data_dir / "tapvid_davis" / "tapvid_davis.pkl",
    }
    missing = [str(expected[n]) for n in a.what if not expected[n].exists()]
    if missing:
        raise SystemExit("Downloaded, but the expected paths are missing (archive layout differs?):\n  "
                         + "\n  ".join(missing))
    print("DOWNLOAD_DONE")


if __name__ == "__main__":
    main()
