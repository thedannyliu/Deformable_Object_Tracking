#!/usr/bin/env bash
# Before moving this repo to another cluster (README.md "Moving to another cluster"): check that every
# file is either in git or covered by one of the routes below, then upload the checkpoints.
#   git      results, logs, team-run predictions, configs and scripts: commit and push them
#   hub      two private Hugging Face repos, at the same paths as in this repo:
#            model   <hf_user>/ditalltracker-checkpoints  <- checkpoints/ditalltracker/ (weights + TensorBoard
#                    logs; its small run records are also in git), checkpoints/cogvideox-2b/empty_prompt_embedding.pt
#            dataset <hf_user>/vr-fair-20261028-prepared  <- data/vr_fair_20261028/prepared/ (the 200 VR-Folding
#                    benchmark clips; re-rendering them takes a vr_fair_rebuild.sbatch run)
#   rsync    optional: prepared-clip copies under results/*/data/ (re-created by each run): RSYNC_LIST.txt
#   skip     public or rebuilt (envs, caches, external/ repos, public weights and datasets)
# It stops (exit 1) if any file is in none of these: an uncommitted file, or an ignored file no rule
# covers. Commit it, or add it to a rule here.
#
# Usage, on the OLD cluster from anywhere (~1 min to check, no GPU):
#   bash migration/upload_untracked.sh [OUT_DIR]            # check only; writes OUT_DIR/RSYNC_LIST.txt
#   UPLOAD=1 bash migration/upload_untracked.sh [OUT_DIR]   # also upload (needs `hf auth login`, write token)
# OUT_DIR defaults to ../deformable_tracking_migration. Re-running is safe: hf upload skips unchanged files.
# ALLOW_UNCOVERED=1 uploads even if some files would be left behind. HF_USER=<name> sets the Hub account.
set -euo pipefail

REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-$REPO/../deformable_tracking_migration}"
mkdir -p "$OUT"
OUT="$(cd "$OUT" && pwd)"
case "$OUT/" in "$REPO"/*) echo "OUT_DIR must be outside the repo ($REPO)" >&2; exit 1 ;; esac

# Repo-relative extended regexes for ignored files.
SKIP_RE='(^|/)(__pycache__|\.pytest_cache|\.cache)/|\.pyc$|^\.venv/|^external/'\
'|^checkpoints/cogvideox-2b/(scheduler|text_encoder|tokenizer|transformer|vae)/'\
'|^checkpoints/cogvideox-2b/([^/]*\.(json|md)|LICENSE|\.gitattributes|\.gitignore)$'\
'|^checkpoints/(alltracker|alltracker_kub|scaled_online)\.pth$'\
'|^data/(alltracker|robotap|tapvid_davis)/|^models/DiTallTracker/demo_video/monkey\.mp4$'
HUB_RE='^checkpoints/ditalltracker/|^checkpoints/cogvideox-2b/empty_prompt_embedding\.pt$|^data/vr_fair_20261028/prepared/'
RSYNC_RE='^results/[^/]+/data/'

cd "$REPO"
IGN="$(mktemp)"; trap 'rm -f "$IGN"' EXIT
git ls-files --others --ignored --exclude-standard -z | tr '\0' '\n' >"$IGN"
sizes() { tr '\n' '\0' | xargs -0 -r stat -c $'%s\t%n' --; }
gb() { awk -F'\t' '{s+=$1} END {printf "%.2f GB, %d files", s/1e9, NR}' "$1"; }

grep -vE "$SKIP_RE" "$IGN" | grep -E "$HUB_RE" | sizes >"$OUT/hub.tsv" || true
grep -vE "$SKIP_RE" "$IGN" | grep -vE "$HUB_RE" | grep -E "$RSYNC_RE" | sizes >"$OUT/rsync.tsv" || true
# rsync -r --files-from takes top-level paths: list each rsync root once.
cut -f2 "$OUT/rsync.tsv" | sed -E 's#^(results/[^/]+/data)/.*#\1#' \
    | sort -u >"$OUT/RSYNC_LIST.txt"
{ grep -vE "$SKIP_RE" "$IGN" | grep -vE "$HUB_RE" | grep -vE "$RSYNC_RE" | sed 's/^/ignored, no route  /' || true
  git ls-files --others --exclude-standard | sed 's/^/not committed      /'
  git diff --name-only HEAD | sed 's/^/uncommitted edit   /'; } >"$OUT/LEFT_BEHIND.txt"

echo "hub      $(gb "$OUT/hub.tsv")  checkpoints/ditalltracker/, empty_prompt_embedding.pt, data/vr_fair_20261028/prepared/"
echo "rsync    $(gb "$OUT/rsync.tsv") (optional)  $(tr '\n' ' ' <"$OUT/RSYNC_LIST.txt")"
ahead="$(git rev-list --count '@{upstream}..HEAD' 2>/dev/null || echo '?')"
echo "git      HEAD $(git rev-parse --short HEAD), $ahead commit(s) not pushed"
if [[ -s "$OUT/LEFT_BEHIND.txt" ]]; then
    echo
    echo "$(wc -l <"$OUT/LEFT_BEHIND.txt") files would be left behind (all in $OUT/LEFT_BEHIND.txt):"
    head -15 "$OUT/LEFT_BEHIND.txt" | sed 's/^/  /'
    echo "Commit them (git add + commit + push), or add a rule to this script."
    [[ "${ALLOW_UNCOVERED:-0}" == 1 ]] || exit 1
fi
[[ "$ahead" == 0 || "$ahead" == '?' ]] || echo "WARNING: push before cloning on the new cluster."

if [[ "${UPLOAD:-0}" == 1 ]]; then
    command -v hf >/dev/null || { echo "hf CLI not on PATH (source .venv/bin/activate)" >&2; exit 1; }
    # HF_USER overrides the logged-in account; the Python API is used because `hf auth whoami` output
    # differs between versions and terminals.
    HF_USER="${HF_USER:-$(python3 -c 'from huggingface_hub import whoami; print(whoami()["name"])' 2>/dev/null || true)}"
    [[ "$HF_USER" =~ ^[A-Za-z0-9][A-Za-z0-9._-]*$ ]] || { echo "bad or missing Hub user '$HF_USER': hf auth login (WRITE token), or set HF_USER" >&2; exit 1; }
    HUB="$HF_USER/ditalltracker-checkpoints"
    SHA="$(git rev-parse --short HEAD)"
    hf upload "$HUB" checkpoints/ditalltracker checkpoints/ditalltracker --private \
        --commit-message "checkpoints/ditalltracker @ $SHA"
    hf upload "$HUB" checkpoints/cogvideox-2b/empty_prompt_embedding.pt \
        checkpoints/cogvideox-2b/empty_prompt_embedding.pt --private \
        --commit-message "CogVideoX-2B empty-prompt T5 embedding cache @ $SHA"
    CLIPS="$HF_USER/vr-fair-20261028-prepared"
    hf upload "$CLIPS" data/vr_fair_20261028/prepared data/vr_fair_20261028/prepared --repo-type dataset \
        --private --commit-message "VR-Folding fair100 prepared clips @ $SHA"
    echo "uploaded (private): https://huggingface.co/$HUB"
    echo "                    https://huggingface.co/datasets/$CLIPS"
fi
