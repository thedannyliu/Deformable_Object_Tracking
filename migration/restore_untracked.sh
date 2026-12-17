#!/usr/bin/env bash
# Restore what git does not hold into a fresh clone on the NEW cluster (README.md "Moving to another
# cluster"). Results, logs, team-run predictions and configs come with the clone itself.
#   1. external/ repos at the commits pinned in configs/trackers.json (alltracker, tapnet, DiTracker, co-tracker)
#   2. from the private Hugging Face repos uploaded by upload_untracked.sh: checkpoints/ditalltracker/ and
#      the CogVideoX empty-prompt embedding (model repo), and the 200 prepared VR-Folding clips in
#      data/vr_fair_20261028/prepared/ (dataset repo)
#   3. reports whether the optional rsync data (results/dot_C01/data) is there
# Safe to re-run: existing repos are kept and hf download skips files it already has.
#
# Usage, from anywhere inside the fresh clone, with the `hf` CLI on PATH and `hf auth login` done:
#   bash migration/restore_untracked.sh
# Environment knobs:
#   HF_USER         account the checkpoints were uploaded to (default: the logged-in account)
#   SKIP_WEIGHTS=1  only clone external/ (no Hugging Face downloads)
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

# 2. checkpoints and prepared clips ----------------------------------------------------------------
if [[ "${SKIP_WEIGHTS:-0}" != 1 ]]; then
    command -v hf >/dev/null || { echo "hf CLI not on PATH: pip install -U huggingface_hub" >&2; exit 1; }
    if [[ -z "${HF_USER:-}" ]]; then
        HF_USER="$(python3 -c 'from huggingface_hub import whoami; print(whoami()["name"])' 2>/dev/null || true)"
        [[ -n "$HF_USER" ]] || { echo "not logged in: run hf auth login, or set HF_USER" >&2; exit 1; }
    fi
    # Paths in the Hub repo match the repo, so download into the repo root; --include keeps the Hub's own
    # .gitattributes from overwriting the repo's.
    hf download "$HF_USER/ditalltracker-checkpoints" --include "checkpoints/*" --local-dir "$REPO"
    rm -rf "$REPO/.cache/huggingface"   # hf download's resume metadata
    echo "ok       checkpoints: $(find checkpoints/ditalltracker -name '*.pth' | wc -l) .pth files"
    hf download "$HF_USER/vr-fair-20261028-prepared" --repo-type dataset --include "data/*" --local-dir "$REPO"
    rm -rf "$REPO/.cache/huggingface"
    n="$(find data/vr_fair_20261028/prepared -name rgb.npy | wc -l)"
    [[ "$n" == 200 ]] && echo "ok       data/vr_fair_20261028/prepared: 200 clips" \
        || echo "WARNING  data/vr_fair_20261028/prepared: $n clips, expected 200"
fi

# 3. optional rsync data -------------------------------------------------------------------------------
echo
for p in results/dot_C01/data; do
    [[ -e "$p" ]] && echo "ok       $p" || echo "absent   $p  (optional: rsync from the old cluster, README.md step 3)"
done
cat <<'EOF'

Next (README.md "Moving to another cluster"): rebuild the environments (step 5), then re-download
the public weights and data (step 6).
EOF
