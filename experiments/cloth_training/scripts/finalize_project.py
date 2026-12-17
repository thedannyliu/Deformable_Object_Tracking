"""Finalize project documentation only after complete preparation and parser checks."""
from pathlib import Path
from datetime import datetime, timezone
import hashlib
import json
import os
import shutil

P = Path('/storage/ice1/2/9/eliu354/Projects/Deformable-Tracking')
D = Path('/storage/ice-shared/cs8803dml/Deformable-Tracking')
root = D/'data/CoTracker3_Kubric/train'
meta = D/'metadata'
selection = json.loads((meta/'source_selection.json').read_text())
summary = json.loads((meta/'summary_500.json').read_text())
state = json.loads((meta/'preparation_status.json').read_text())
ids = [f'{i:04d}' for i in range(500)]
assert state['state'] == 'complete' and state['completed'] == 500 and not state['errors']
assert summary['status'] == 'ready' and summary['count'] == 500
assert summary['frames'] == 60000 and summary['sequence_ids'] == ids
assert summary['revision'] == selection['revision']
assert sorted(x.name for x in root.iterdir()) == ids
assert all(x.is_dir() and not x.is_symlink() for x in root.iterdir())
assert not list((D/'.staging').iterdir()), 'Partial extraction remains'
assert (D/'manifests/sequences_500.txt').read_text().splitlines() == ids
manifest = [json.loads(line) for line in (D/'manifests/sequences_500.jsonl').read_text().splitlines()]
assert [r['sequence_id'] for r in manifest] == ids
assert sorted(x.stem for x in (meta/'sequences').glob('*.json')) == ids
receipt_hashes = {}
total_bytes = 0
file_count = 0
point_counts = []
nonfinite_cases = []
for seq, entry in zip(ids, selection['archives']):
    receipt = meta/'sequences'/(seq+'.json')
    raw = receipt.read_bytes()
    record = json.loads(raw)
    assert record['sequence_id'] == seq and record['status'] == 'ready'
    assert record['revision'] == selection['revision']
    assert record['source_archive'] == entry['path'] == seq+'.tar.gz'
    assert record['archive_sha256'] == entry['lfs']['oid']
    assert record['frames'] == 120 and record['height'] == record['width'] == 512
    assert record['channels'] == 3
    assert record['trajectory_shape_N_T_XY'][1:] == [120, 2]
    assert record['visibility_shape_N_T'] == record['trajectory_shape_N_T_XY'][:2]
    assert (root/seq/(seq+'.npy')).is_file()
    assert len(list((root/seq/'frames').iterdir())) == 120
    assert len(record['files']) > 120
    assert all(len(f['sha256']) == 64 for f in record['files'])
    assert sum(f['bytes'] for f in record['files']) == record['extracted_bytes']
    total_bytes += record['extracted_bytes']
    file_count += len(record['files'])
    point_counts.append(record['trajectory_shape_N_T_XY'][0])
    if record.get('nonfinite_coordinate_values',0):
        assert record['all_nonfinite_pairs_occluded']
        nonfinite_cases.append({'sequence_id':seq,'nonfinite_coordinate_values':record['nonfinite_coordinate_values'], 'nonfinite_point_frame_pairs':record['nonfinite_point_frame_pairs']})
    receipt_hashes[seq] = hashlib.sha256(raw).hexdigest()
assert total_bytes == summary['extracted_bytes']
checks = []
for name in ['official_loader_check_0000.json', 'official_loader_check_0249_0488_0499.json']:
    check = json.loads((meta/name).read_text())
    assert check['status'] == 'passed'
    checks.append(name)
assert check['dataset_count_at_check'] == 500 and check['requested_seq_len'] == 120
assert [s['sequence_id'] for s in check['samples']] == ['0249','0488','0499']

assert all(sample['video_shape'] == [120,3,384,512] and sample['trajectory_shape'] == [120,768,2] for sample in check['samples'])
quality_path = meta/'source_quality_0488.json'
quality = json.loads(quality_path.read_text())
assert quality['nonfinite_point_frame_pairs'] == 1 and quality['nonfinite_point_frame_pairs_marked_visible'] == 0
quality['decision'] = 'Retained byte-for-byte in the ready subset; official full-120-frame loader check passed.'
quality['official_loader_check'] = 'official_loader_check_0249_0488_0499.json'
quality_path.write_text(json.dumps(quality,indent=2)+'\n')
(P/'metadata/source_quality_0488.json').write_text(quality_path.read_text())

assert (P/'data').is_symlink() and (P/'data').resolve() == D/'data'
parser_source = json.loads((P/'metadata/official_parser_source.json').read_text())
(meta/'official_parser_source.json').write_text(json.dumps(parser_source,indent=2)+'\n')
usage = {'dataset_root': str(root), 'subset': '0000-0499', 'sequence_count':500,
         'frames_per_sequence':120, 'resolution':[512,512],
         'annotation': '<sequence_id>/<sequence_id>.npy', 'rgb_frames':'<sequence_id>/frames/',
         'raw_coords_axes':['points','frames','xy'], 'raw_visibility_true':'occluded',
         'official_parser_inverts_visibility':True, 'artificial_train_val_split':False,
         'source_dataset':'https://huggingface.co/datasets/facebook/CoTracker3_Kubric',
         'source_revision':selection['revision']}
(meta/'dataset_config.json').write_text(json.dumps(usage,indent=2)+'\n')
usage_bytes = shutil.disk_usage(D)
audit = {'status':'ready', 'checked_at':datetime.now(timezone.utc).isoformat(),
         'count':500,'frames':60000,'extracted_bytes':total_bytes,
         'extracted_GiB':total_bytes/2**30,'files':file_count,
         'point_count_min':min(point_counts),'point_count_max':max(point_counts),
         'shared_free_bytes_at_completion':usage_bytes.free,
         'source_revision':selection['revision'],'archive_checksums_match_selection':True,
         'preserved_native_occluded_nonfinite_cases':nonfinite_cases,
         'all_frames_decoded_during_preparation':True,
         'all_files_hashed_during_preparation':True,
         'sequence_receipt_sha256':receipt_hashes,'official_loader_checks':checks,
         'dataset_root':str(root),'scratch_workspace':str(P),
         'training_or_inference_run':False,'persistent_archive_copies':False,
         'slurm_job_ids':{n:(P/'metadata'/n).read_text().strip() for n in
             ['pilot_job_id.txt','full_job_id.txt','resume_job_id.txt','diagnostic_job_id.txt','loader_first_job_id.txt','loader_final_job_id.txt']}}
(meta/'final_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
(P/'metadata/final_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
readme = f'''# Deformable-Tracking

Ready: **500 CoTracker3 Kubric sequences (0000-0499)**, 60,000 original RGB frames, 120 frames per sequence at 512 x 512. This is a deterministic subset, without an artificial train/validation split.

Shared project: `{D}`
Native dataset root (pass this to `KubricMovifDataset`): `{root}`
Personal code/environment workspace: `{P}`
The scratch workspace's `data` symlink points to the shared `data` directory.

Source: https://huggingface.co/datasets/facebook/CoTracker3_Kubric
Pinned dataset revision: `{selection['revision']}`
Upstream dataset license: Apache-2.0 (see metadata/upstream_README.txt).
Extracted data: {total_bytes/2**30:.2f} GiB ({total_bytes:,} bytes). Downloaded archives were verified and removed after extraction; no duplicate archive set is retained.

Each `train/<id>/` contains the original `<id>.npy`, `frames/`, and all other source files including depth/segmentation-related data. No annotations were discarded, converted or resized. The dictionary annotation retains camera, coords, coords_depth, depth, metadata, segmentations and visibility.

Raw `coords` axes are [points, frames, xy]. Raw `visibility=True` means OCCLUDED. The official parser applies logical_not and transposes to [frames, points]; account for this when writing a custom loader.

All 500 archive SHA256 values match the pinned Hugging Face LFS hashes. Every RGB image was fully decoded, annotation shapes/finite visible coordinates were checked, and every extracted file was hashed. Official CoTracker CPU loader checks passed for 0000, 0249, 0488 and 0499; the final check read full 120-frame samples and counted all 500 sequences. Source sequence 0488 contains two infinite coordinate values for one occluded point in frame 117. Its original bytes are preserved; the official parser filters such trajectories before sampling. See metadata/source_quality_0488.json. No visible coordinates are nonfinite. See metadata/final_audit.json, metadata/sequences/, metadata/summary_500.json and manifests/sequences_500.txt / .jsonl for receipts and ordered sequence lists.

The unmodified official parser source is pinned to commit `{parser_source['commit']}` in `external/co-tracker` under the scratch workspace. The minimal preparation `.venv` contains NumPy/Pillow, not the full training stack. Loader validation used an existing tracking environment read-only; no training or model inference has run.

Keep code, Git repositories, Python environments, credentials and Slurm logs in personal scratch. This course directory is class-readable; project files are owner-writable. Run preparation, loading, training and simulation through Slurm, not on login nodes.

Preparation scripts and CPU Slurm templates are in the scratch workspace's `scripts/`; metadata records the job IDs. To inspect provenance, read `metadata/dataset_config.json`. Existing validated sequences are reused by `scripts/prepare_kubric.py --limit 500 --workers 4` when run with the preparation environment in a CPU Slurm job.
'''
(P/'README.md').write_text(readme)
(D/'README.txt').write_text(readme)
print('FINAL AUDIT PASSED',json.dumps({k:v for k,v in audit.items() if k!='sequence_receipt_sha256'}),flush=True)

