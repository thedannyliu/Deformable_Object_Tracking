#!/usr/bin/env bash
# Restore what git does not hold into a fresh clone on the NEW cluster (README.md "Moving to another
# cluster"). Results, logs, team-run predictions and configs come with the clone itself.
#   1. external/ repos at the commits pinned in configs/trackers.json (alltracker, tapnet, DiTracker, co-tracker)
#   2. checkpoints/ditalltracker/ and the CogVideoX empty-prompt embedding from the private Hugging Face
#      model repo uploaded by upload_untracked.sh
#   3. reports which rsync-only paths (data/DOT, VR-Folding clips, results/*/data) are still missing
# Safe to re-run: existing repos are kept and hf download skips files it already has.
#
# Usage, from anywhere inside the fresh clone, with the `hf` CLI on PATH and `hf auth login` done:
#   bash migration/restore_untracked.sh
# Environment knobs:
#   HF_USER         account the checkpoints were uploaded to (default: the logged-in account)
#   SKIP_WEIGHTS=1  only clone external/ and check the rsync data
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO"

# 1. external repos ------------------------------------------------------------------------------
for name in alltracker tapnet DiTracker co-tracker; do
    read -r url commit < <(python3 -c 'import json,sys; s=json.load(open("configs/trackers.json"))[sys.argv[1]]; print(s["url"], s["commit"])' "$name")
    dir="external/$name"
    if [[ ! -d "$dir/.git" ]]; then
        git clone --quiet "$url" "$dir"
        git -C "$dir" checkout --quiet "$commit"
    fi
    have="$(git -C "$dir" rev-parse HEAD)"
    [[ "$have" == "$commit" ]] && echo "ok       $dir @ ${commit:0:7}" || echo "WARNING  $dir is at ${have:0:7}, pinned ${commit:0:7}"
done

# 2. checkpoints -----------------------------------------------------------------------------------
if [[ "${SKIP_WEIGHTS:-0}" != 1 ]]; then
    command -v hf >/dev/null || { echo "hf CLI not on PATH: pip install -U huggingface_hub" >&2; exit 1; }
    if [[ -z "${HF_USER:-}" ]]; then
        HF_USER="$(hf auth whoami | sed -nE 's/^(user=)?([^ ]+).*/\2/p' | head -1)"
        [[ -n "$HF_USER" ]] || { echo "not logged in: run hf auth login, or set HF_USER" >&2; exit 1; }
    fi
    # Paths in the Hub repo match the repo, so download into the repo root; --include keeps the Hub's own
    # .gitattributes from overwriting the repo's.
    hf download "$HF_USER/ditalltracker-checkpoints" --include "checkpoints/*" --local-dir "$REPO"
    rm -rf "$REPO/.cache/huggingface"   # hf download's resume metadata
    echo "ok       checkpoints: $(find checkpoints/ditalltracker -name '*.pth' | wc -l) .pth files"
fi

# 3. rsync-only data -------------------------------------------------------------------------------
echo
for p in data/DOT/C01-10.zip data/vr_fair_20261028/prepared results/dot_C01/data; do
    [[ -e "$p" ]] && echo "ok       $p" || echo "missing  $p  (rsync from the old cluster: README.md step 3)"
done
cat <<'EOF'

Next (README.md "Moving to another cluster"): rebuild the environments (step 5), then re-download
the public weights and data (step 6).
EOF
