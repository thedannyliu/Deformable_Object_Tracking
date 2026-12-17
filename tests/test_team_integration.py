import csv
import io
from pathlib import Path
import subprocess
import sys

from tracking_benchmark.recovery.neighborhood_model import NeighborhoodModel
from tracking_benchmark.recovery.temporal_model import TemporalModel
from tracking_benchmark.recovery.types import RecoveryConfig

ROOT = Path(__file__).resolve().parents[1]


def test_benchmark_and_recovery_entry_points():
    for args, flag in [(["run", "--help"], "--plan"),
                       (["recover", "--help"], "--endpoint-cache"),
                       (["--clip", "unused", "--help"], "--endpoint-cache")]:
        output = subprocess.check_output(
            [sys.executable, "-m", "tracking_benchmark", *args], cwd=ROOT, text=True)
        assert flag in output
    weights = ROOT / "configs/models"
    assert NeighborhoodModel.load(weights / "neighborhood_model.json").neighbor_count == RecoveryConfig().neighbor_count
    TemporalModel.load(weights / "temporal_model.json")


def test_fusion_results_and_cloth_report_share_the_cohort():
    folder = ROOT / "docs/experiments/2026-12-17-vr-fair100-ditalltracker"
    with (folder / "team_runs_per_clip.csv").open() as f:
        benchmark = {(r["group"], r["condition"]): r for r in csv.DictReader(f)
                     if r["run"] == "dit_fresh"}
    with (ROOT / "experiments/cloth_training/evidence/cloth-event-per-asset.csv").open() as f:
        cloth = {(r["asset"], r["condition"]): r for r in csv.DictReader(f)
                 if r["model"] == "Fresh CogVideoX + CoTracker3 / VR 3968"}
    assert len(benchmark) == 192
    assert benchmark.keys() == cloth.keys()
    assert all(benchmark[k]["category"] == cloth[k]["category"] for k in cloth)


def test_reproduce_final_report_table_3():
    code = ROOT / "experiments/cloth_training/reproduce_team_table.py"
    result = subprocess.check_output([sys.executable, str(code)], text=True)
    rows = list(csv.reader(io.StringIO(result)))
    assert rows[0][3:] == ["average_jaccard", "moving_pck4", "reappearance_pck4",
                           "reappearance_correct_visible4"]
    assert [row[3:] for row in rows[1:]] == [
        ["38.25", "3.31", "16.49", "14.27"], ["41.76", "16.46", "28.31", "22.58"],
        ["32.89", "1.60", "11.35", "6.66"], ["37.05", "12.43", "27.03", "22.72"],
        ["50.16", "6.69", "24.29", "3.95"], ["55.30", "19.61", "32.21", "6.59"],
        ["48.27", "4.90", "25.47", "4.52"], ["38.81", "6.88", "20.40", "14.56"],
    ]
