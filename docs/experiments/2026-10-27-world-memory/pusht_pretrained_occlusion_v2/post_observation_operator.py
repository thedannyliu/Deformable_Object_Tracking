"""Reproduce supplemental f65 / f65..72 metrics, without inference or video edits."""
from pathlib import Path
import json
import sys

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT))
from scripts.world_memory.core import sha256
from scripts.world_memory.data import load_episode
from scripts.world_memory.pretrained_occlusion import load_arrays
from scripts.world_memory.pretrained_occlusion_report import mse

root = ROOT/'results/world_memory/pusht_pretrained_occlusion_v2'
output = Path(__file__).parent
report = json.loads((output/'report.json').read_text())
assert sha256(root/'manifest.json') == report['manifest_sha256']
manifest = json.loads((root/'manifest.json').read_text())
rows = []
for source in manifest['config']['sources']:
    episode = load_episode('pusht', source['episode'])
    reference = episode.rgb[:source['frames']]
    clean = load_arrays(root, f"episode{source['episode']}_clean")
    for condition in ['clean', 'partial', 'full']:
        arrays = load_arrays(root, f"episode{source['episode']}_{condition}")
        for phase, ids in [('first_after_clear_observation', [65]),
                           ('after_clear_before_washout', list(range(65, 73)))]:
            rows.append(dict(episode=source['episode'], condition=condition, phase=phase,
                             frames=ids, forecast_mse=mse(arrays['predicted_rgb'], reference, ids),
                             clean_control_mse=mse(clean['predicted_rgb'], reference, ids)))
saved = json.loads((output/'post_observation_metrics.json').read_text())
assert saved['rows'] == rows
print('VERIFIED supplemental metrics: 12 source/condition/phase rows, exact readback')
