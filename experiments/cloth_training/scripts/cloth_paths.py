"""Paths shared by the cloth training and benchmark entry points."""
import os
import sys
from pathlib import Path

CLOTH_EXPERIMENT = Path(__file__).resolve().parents[1]
CLOTH_REPOSITORY = CLOTH_EXPERIMENT.parents[1]
CLOTH_BENCHMARK = Path(os.environ.get("CLOTH_BENCHMARK_ROOT", CLOTH_REPOSITORY)).resolve()
CLOTH_EXTERNAL = Path(os.environ.get("CLOTH_EXTERNAL", CLOTH_REPOSITORY / "external")).resolve()
CLOTH_STORAGE = Path(os.environ.get("CLOTH_STORAGE", "/storage/ice-shared/cs8803dml/Deformable-Tracking")).resolve()

sys.path.insert(0, str(CLOTH_REPOSITORY))
