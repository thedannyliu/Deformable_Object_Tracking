"""Download only the three authorized official sample categories, recording hashes."""
import hashlib
import json
from pathlib import Path
import gdown

ROOT = Path(__file__).resolve().parents[1]
url = 'https://drive.google.com/drive/folders/1emeePJieKG0wwYZt4PY1E7GW2_mIJVrk'
files = gdown.download_folder(url=url, output=str(ROOT/'data/trackdeform_samples'), skip_download=True, quiet=True)
records = []
for item in files:
    if not any(item.path.startswith('input_data/'+category+'/') for category in ['fabric', 'cloth', 'dlo']):
        continue
    dest = ROOT/'data/trackdeform_samples'/item.path
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        result = gdown.download(id=item.id, output=str(dest), quiet=False, resume=True)
        if result is None:
            raise RuntimeError(f'Download failed: {item.path}')
    h = hashlib.sha256()
    with dest.open('rb') as f:
        for block in iter(lambda: f.read(8*1024*1024), b''):
            h.update(block)
    records.append(dict(path=str(dest.relative_to(ROOT)), drive_id=item.id, bytes=dest.stat().st_size, sha256=h.hexdigest()))
    print(json.dumps(records[-1]), flush=True)
    (ROOT/'docs/experiments/2026-09-16/trackdeform_downloads.json').write_text(json.dumps(dict(source=url, files=records), indent=2))
