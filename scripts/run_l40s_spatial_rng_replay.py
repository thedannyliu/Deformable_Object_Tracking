"""Archive the preliminary correction and replay without disturbing support-point RNG."""
from pathlib import Path
import shutil,subprocess,sys
ROOT=Path(__file__).resolve().parents[1]
old=ROOT/'results/l40s_spatial_corrected_20260917';archive=ROOT/'results/l40s_spatial_correction_preliminary_20260917'
if not archive.exists():shutil.move(str(old),str(archive))
subprocess.run([sys.executable,str(ROOT/'scripts/run_l40s_spatial_corrected.py')],check=True,cwd=ROOT)
