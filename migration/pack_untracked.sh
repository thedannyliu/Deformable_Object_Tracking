#!/usr/bin/env bash
# Sort every file of this repo that git does not track into one of four groups, for moving the repo
# to another cluster (README.md "Moving to another cluster"):
#   bundle   small files that exist only here (configs, logs, results, two code files, team runs):
#            packed into deformable_tracking_untracked.tar.gz with a MANIFEST.tsv
#   weights  checkpoints/ditalltracker/ (trained runs): uploaded to a private Hugging Face model repo
#   rsync    large third-party / team data that is not re-hosted: listed in RSYNC_LIST.txt
#   skip     public or rebuilt (envs, caches, external/ repos, public weights and datasets)
# A file that matches none of the patterns below goes in the bundle, so new files are never dropped.
#
# Usage, on the OLD cluster from anywhere (reads ~70 MB, no GPU, ~1 min):
#   bash migration/pack_untracked.sh [OUT_DIR]            # default OUT_DIR: ../deformable_tracking_migration
#   UPLOAD=1 bash migration/pack_untracked.sh [OUT_DIR]   # also upload bundle + weights (needs `hf auth login`)
# With UPLOAD=1 it creates/updates two PRIVATE repos under the logged-in Hugging Face account:
#   <hf_user>/ditalltracker-checkpoints        (model)    <- checkpoints/ditalltracker/   (~5.1 GB)
#   <hf_user>/deformable-tracking-untracked    (dataset)  <- the bundle and its manifest  (~65 MB)
# Re-running is safe: hf upload skips files the repo already has.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-$REPO/../deformable_tracking_migration}"
mkdir -p "$OUT/bundle"
OUT="$(cd "$OUT" && pwd)"
case "$OUT/" in "$REPO"/*) echo "OUT_DIR must be outside the repo ($REPO)" >&2; exit 1 ;; esac

# Repo-relative extended regexes, checked in this order.
SKIP_RE='(^|/)(__pycache__|\.pytest_cache|\.cache)/|\.pyc$|^\.venv/|^external/'\
'|^checkpoints/cogvideox-2b/(scheduler|text_encoder|tokenizer|transformer|vae)/|^checkpoints/cogvideox-2b/[^/]*\.(json|md)$|^checkpoints/cogvideox-2b/LICENSE$'\
'|^checkpoints/(alltracker|alltracker_kub|scaled_online)\.pth$'\
'|^data/(alltracker|robotap|tapvid_davis)/|^models/DiTallTracker/demo_video/monkey\.mp4$'
WEIGHTS_RE='^checkpoints/ditalltracker/'
RSYNC_RE='^data/DOT/|^data/vr_fair_20261028/prepared/|^results/dot_C01/data/'

cd "$REPO"
ALL="$(mktemp)"; trap 'rm -f "$ALL"' EXIT
git ls-files --others -z | tr '\0' '\n' >"$ALL"   # untracked + ignored (no submodules here)

# <bytes>\t<path> per file; one stat call per batch (one per file takes minutes on network storage).
# stat without -L: a symlink is recorded, and archived, as a link.
sizes() { tr '\n' '\0' | xargs -0 -r stat -c $'%s\t%n' --; }
gb() { awk -F'\t' '{s+=$1} END {printf "%.2f GB, %d files", s/1e9, NR}' "$1"; }

N_SKIP="$(grep -cE "$SKIP_RE" "$ALL" || true)"   # not sized: ~160k files
grep -vE "$SKIP_RE" "$ALL" | grep -E "$WEIGHTS_RE" | sizes >"$OUT/weights.tsv" || true
grep -vE "$SKIP_RE" "$ALL" | grep -vE "$WEIGHTS_RE" | grep -E "$RSYNC_RE" | sizes >"$OUT/rsync.tsv" || true
grep -vE "$SKIP_RE" "$ALL" | grep -vE "$WEIGHTS_RE" | grep -vE "$RSYNC_RE" | sizes >"$OUT/bundle/MANIFEST.tsv" || true

# rsync -r --files-from takes top-level paths; list each rsync root once.
cut -f2 "$OUT/rsync.tsv" | sed -E 's#^(data/DOT|data/vr_fair_20261028/prepared|results/dot_C01/data)/.*#\1#' \
    | sort -u >"$OUT/RSYNC_LIST.txt"

cut -f2 "$OUT/bundle/MANIFEST.tsv" >"$OUT/bundle.list"
tar -czf "$OUT/bundle/deformable_tracking_untracked.tar.gz" --verbatim-files-from -T "$OUT/bundle.list"
git rev-parse HEAD >"$OUT/bundle/GIT_COMMIT"

echo "bundle   $(gb "$OUT/bundle/MANIFEST.tsv") -> $OUT/bundle/deformable_tracking_untracked.tar.gz" \
     "($(du -h "$OUT/bundle/deformable_tracking_untracked.tar.gz" | cut -f1) compressed)"
echo "weights  $(gb "$OUT/weights.tsv")  checkpoints/ditalltracker/"
echo "rsync    $(gb "$OUT/rsync.tsv")  $(tr '\n' ' ' <"$OUT/RSYNC_LIST.txt")"
echo "skipped  $N_SKIP files (envs, caches, external/, public weights and data: rebuilt or re-downloaded)"
echo
echo "largest bundled files (check nothing big slipped in):"
sort -t$'\t' -k1,1nr "$OUT/bundle/MANIFEST.tsv" | head -5 | awk -F'\t' '{printf "  %8.1f MB  %s\n", $1/1e6, $2}'

if [[ "${UPLOAD:-0}" == 1 ]]; then
    command -v hf >/dev/null || { echo "hf CLI not on PATH (source .venv/bin/activate)" >&2; exit 1; }
    HF_USER="$(hf auth whoami | sed -nE 's/^(user=)?([^ ]+).*/\2/p' | head -1)"
    [[ -n "$HF_USER" ]] || { echo "not logged in: hf auth login (with a WRITE token)" >&2; exit 1; }
    SHA="$(git rev-parse --short HEAD)"
    hf upload "$HF_USER/deformable-tracking-untracked" "$OUT/bundle" . --repo-type dataset --private \
        --commit-message "untracked files of Deformable_Object_Tracking @ $SHA"
    hf upload "$HF_USER/ditalltracker-checkpoints" checkpoints/ditalltracker . --private \
        --commit-message "checkpoints/ditalltracker @ $SHA"
    echo "uploaded (private): https://huggingface.co/datasets/$HF_USER/deformable-tracking-untracked"
    echo "                    https://huggingface.co/$HF_USER/ditalltracker-checkpoints"
fi
