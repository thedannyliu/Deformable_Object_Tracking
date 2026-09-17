"""Record available source/input hashes and scheduler states without altering runs."""
import hashlib
import json
import subprocess
from datetime import datetime, timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DOC=ROOT/'docs/experiments/2026-09-16'


def sha(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(8*1024*1024),b''):digest.update(block)
    return digest.hexdigest()


def main():
    target=DOC/'provenance.json'
    previous=json.loads(target.read_text()) if target.exists() else {}
    manifest=json.loads((DOC/'lsfodyssey_manifest.json').read_text())
    files=list((ROOT/'checkpoints').glob('*.pth'))+list((ROOT/'checkpoints').glob('*.pt'))
    for rel in manifest['pilot']:
        files.extend((ROOT/rel/name) for name in ['rgb.mp4','deps.npz','intris.npz','track.npz'])
    old=previous.get('files',{});records={}
    for path in files:
        name=str(path.relative_to(ROOT));stat=path.stat()
        cached=old.get(name)
        records[name]=cached if cached and cached['bytes']==stat.st_size and cached['mtime_ns']==stat.st_mtime_ns else dict(bytes=stat.st_size,mtime_ns=stat.st_mtime_ns,sha256=sha(path))
    sources={}
    for path in (ROOT/'external').iterdir():
        if (path/'.git').exists():
            sources[path.name]=subprocess.check_output(['git','-C',str(path),'rev-parse','HEAD'],text=True).strip()
    jobs='5836804,5836814,5836816,5836817,5836818,5836826,5836829,5836830,5836832,5836833,5836835,5836837,5836841,5836842,5836852,5836883,5836885,5836963,5836964,5836968,5836969,5836973,5836992,5837358,5837417,5837436'
    scheduler=subprocess.check_output(['sacct','-j',jobs,'-X','--parsable2','--format=JobID,State,Elapsed,ExitCode,NodeList'],text=True)
    (DOC/'jobs.psv').write_text(scheduler)
    target.write_text(json.dumps(dict(recorded_utc=datetime.now(timezone.utc).isoformat(),
        repository_commit=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),
        interpretation='Current source snapshot and input identity; not a claim that all historical jobs executed this exact revision. See execution log for integration fixes. Unchanged large input hashes are reused only when byte size and modification time match.',
        upstream_commits=sources,files=records,
        scripts={str(p.relative_to(ROOT)):sha(p) for p in sorted((ROOT/'scripts').glob('*.py'))}),indent=2))


if __name__=='__main__':main()
