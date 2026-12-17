#!/usr/bin/env bash
# Restore everything git does not track into a fresh clone on the NEW cluster
# (README.md "Moving to another cluster"). Made by pack_untracked.sh on the old cluster.
#   1. external/ repos at the commits pinned in configs/trackers.json (alltracker, tapnet, DiTracker, co-tracker)
#   2. the bundle of small untracked files, checked against its MANIFEST.tsv
#   3. checkpoints/ditalltracker/ from the private Hugging Face model repo
#   4. reports which rsync-only paths (data/DOT, VR-Folding clips, results/dot_C01/data) are still missing
# Existing files are never overwritten, so it is safe to re-run.
#
# Usage, from anywhere inside the fresh clone, with the `hf` CLI on PATH and `hf auth login` done:
#   bash migration/restore_untracked.sh
# Environment knobs:
#   HF_USER       account the repos were uploaded to (default: the logged-in account)
#   BUNDLE_DIR    folder already holding deformable_tracking_untracked.tar.gz + MANIFEST.tsv
#                 (e.g. copied by rsync); skips the bundle download
#   SKIP_WEIGHTS=1  do not download checkpoints/ditalltracker/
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

need_hf() {
    command -v hf >/dev/null || { echo "hf CLI not on PATH: pip install -U huggingface_hub" >&2; exit 1; }
    if [[ -z "${HF_USER:-}" ]]; then
        HF_USER="$(hf auth whoami | sed -nE 's/^(user=)?([^ ]+).*/\2/p' | head -1)"
        [[ -n "$HF_USER" ]] || { echo "not logged in: run hf auth login, or set HF_USER" >&2; exit 1; }
    fi
}

# 2. bundle --------------------------------------------------------------------------------------
if [[ -z "${BUNDLE_DIR:-}" ]]; then
    need_hf
    BUNDLE_DIR="$REPO/../deformable_tracking_migration/bundle"
    hf download "$HF_USER/deformable-tracking-untracked" --repo-type dataset --local-dir "$BUNDLE_DIR"
fi
tar -xzf "$BUNDLE_DIR/deformable_tracking_untracked.tar.gz" -C "$REPO" --skip-old-files
bad=0
while IFS=$'\t' read -r size f; do
    if [[ ! -e "$f" && ! -L "$f" ]]; then echo "MISSING  $f"; bad=$((bad + 1))
    elif [[ ! -L "$f" && "$(stat -c %s -- "$f")" != "$size" ]]; then echo "SIZE     $f (expected $size; kept the existing file)"; bad=$((bad + 1))
    fi
done <"$BUNDLE_DIR/MANIFEST.tsv"
echo "bundle: $(wc -l <"$BUNDLE_DIR/MANIFEST.tsv") files, $bad problems (packed at commit $(cut -c1-7 "$BUNDLE_DIR/GIT_COMMIT" 2>/dev/null || echo '?'))"

# 3. trained checkpoints ---------------------------------------------------------------------------
if [[ "${SKIP_WEIGHTS:-0}" != 1 ]]; then
    need_hf
    hf download "$HF_USER/ditalltracker-checkpoints" --local-dir checkpoints/ditalltracker
    rm -rf checkpoints/ditalltracker/.cache   # hf download's resume metadata
fi

# 4. rsync-only data -------------------------------------------------------------------------------
echo
for p in data/DOT/C01-10.zip data/vr_fair_20261028/prepared results/dot_C01/data; do
    [[ -e "$p" ]] && echo "ok       $p" || echo "missing  $p  (rsync from the old cluster: README.md step 3)"
done
cat <<'EOF'

Next (README.md "Moving to another cluster"): rebuild the environments (step 5), then re-download
the public weights and data (step 6).
EOF
