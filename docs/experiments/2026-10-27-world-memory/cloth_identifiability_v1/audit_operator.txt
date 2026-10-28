"""Source-only observation-window collisions; never runs a learned model."""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import numpy as np

from .core import ROOT, code_version, read_json, runtime, sha256, write_json


def exact_frames(a, b):
    """Exact equality of each complete sample, with no tolerance/quantization."""
    if a.shape != b.shape or a.dtype != b.dtype or a.ndim < 2:
        raise ValueError('Shape/dtype mismatch or no sample dimensions')
    return np.all(a == b, axis=tuple(range(1, a.ndim)))


def collision_targets(rgb_equal, action_equal, history):
    """Target t uses RGB[t-H:t] and actions[t-H:t+1], including action(t)."""
    rgb_equal = np.asarray(rgb_equal, dtype=bool)
    action_equal = np.asarray(action_equal, dtype=bool)
    if rgb_equal.ndim != 1 or rgb_equal.shape != action_equal.shape or history < 1:
        raise ValueError('Invalid equality timelines/history')
    n = len(rgb_equal)
    result = np.zeros(n, dtype=bool)
    for t in range(history, n):
        result[t] = rgb_equal[t-history:t].all() and action_equal[t-history:t+1].all()
    return result


def shared_output_bounds(a, b):
    """Equal-prior pair: any common deterministic output has MSE >= d²/4.

    The mean Euclidean point error is >= mean ||a_i-b_i||/2. This is a
    conditional information bound, NOT an empirical model error or Bayes risk
    for arbitrary priors. The MSE includes coordinate averaging.
    """
    if a.shape != b.shape or a.ndim != 3 or a.shape[-1] != 3:
        raise ValueError('Expected [frame, fixed point, xyz]')
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ValueError('Nonfinite target')
    delta = a.astype(np.float64)-b.astype(np.float64)
    return dict(mse=np.mean(delta**2, axis=(1, 2))/4,
                mean_point_error=np.linalg.norm(delta, axis=-1).mean(1)/2)


def intervals(mask):
    changes = np.diff(np.r_[False, mask, False].astype(int))
    return [[int(a), int(b)] for a, b in zip(np.flatnonzero(changes == 1),
                                            np.flatnonzero(changes == -1))]


def _summary(mask, metrics):
    return dict(frames=int(mask.sum()), **{
        key: float(value[mask].mean()) if mask.any() else None
        for key, value in metrics.items()})


def audit(config_path, output):
    config_path, output = Path(config_path), Path(output)
    config = read_json(config_path)
    if output.exists():
        raise FileExistsError(output)
    source = ROOT/config['source']
    primary = read_json(source/'report.json')
    previous_path = ROOT/config['independent_GT_audit']
    previous = read_json(previous_path)
    assert primary['status'] == 'completed_render_measurements'
    assert previous['status'] == 'passed_independent_matched_cloth_GT_audit'
    assert previous['source_report_sha256'] == sha256(source/'report.json')
    physics_path = ROOT/primary['source_report']
    assert sha256(physics_path) == primary['source_report_sha256']
    physics = read_json(physics_path)
    assert [p['seed'] for p in primary['pairs']] == config['seeds']
    assert [p['seed'] for p in previous['cases']] == config['seeds']
    assert [p['seed'] for p in physics['pairs']] == config['seeds']
    output.mkdir(parents=True)
    provenance = dict(config_sha256=sha256(config_path),
                      source_report_sha256=sha256(source/'report.json'),
                      independent_GT_audit_sha256=sha256(previous_path),
                      physics_report_sha256=sha256(physics_path),
                      operator_sha256=sha256(__file__), code=code_version(), **runtime())
    report = dict(status='running', role='posthoc_development_GT_identifiability_only',
                  config=config, provenance=provenance, cases=[])
    write_json(output/'report.json', report)
    rows = []
    display = []
    for pair, physical, certified in zip(primary['pairs'], physics['pairs'], previous['cases']):
        assert pair['passed'] and physical['passed']
        worlds = []
        hashes = []
        for rendered, variant in zip(pair['variants'], physical['variants']):
            trajectory = ROOT/variant['path']/'trajectory.npz'
            scene = ROOT/variant['path']/'scene.xml'
            images_path = ROOT/rendered['renders']
            assert sha256(trajectory) == variant['trajectory_sha256'] == rendered['source_sha256']
            assert sha256(scene) == variant['scene_sha256'] == rendered['scene_sha256']
            assert sha256(images_path) == rendered['renders_sha256']
            with np.load(trajectory) as d:
                state = {k: d[k] for k in ['xyz', 'actions', 'material_vertex_ids',
                         'source_frame_ids', 'timestamps', 'initial_qpos', 'initial_qvel']}
            with np.load(images_path) as d:
                images = {k: d[k] for k in ['rgb', 'source_frame_ids', 'object_masks', 'point_visible']}
            assert images['rgb'].dtype == np.uint8 and images['rgb'].shape == (230, 2, 128, 128, 3)
            assert state['actions'].shape == (230, 16) and np.isfinite(state['actions']).all()
            np.testing.assert_array_equal(state['source_frame_ids'], np.arange(230))
            np.testing.assert_array_equal(images['source_frame_ids'], state['source_frame_ids'])
            np.testing.assert_array_equal(state['material_vertex_ids'], [18, 22, 26, 36, 40, 54, 58, 62])
            worlds.append((state, images))
            hashes.append(dict(trajectory=str(trajectory), trajectory_sha256=sha256(trajectory),
                               renders=str(images_path), renders_sha256=sha256(images_path),
                               scene_sha256=sha256(scene)))
        (a, ar), (b, br) = worlds
        for key in ['initial_qpos', 'initial_qvel', 'material_vertex_ids', 'source_frame_ids', 'timestamps']:
            np.testing.assert_array_equal(a[key], b[key])
        assert hashes[0]['scene_sha256'] == hashes[1]['scene_sha256']
        release = config['shared_actions_from']
        np.testing.assert_array_equal(a['actions'][release:], b['actions'][release:])
        n = len(a['xyz']); t = np.arange(n)
        rgb_equal = exact_frames(ar['rgb'][:, 1], br['rgb'][:, 1])
        action_equal = exact_frames(a['actions'], b['actions'])
        start, stop = pair['common_full_pixel_interval']
        rs, re = pair['common_valid_reappearance_interval']
        assert [start, stop] == certified['hidden_interval']
        assert [rs, re] == certified['reveal_interval']
        hidden = (t >= start) & (t < stop)
        reveal = (t >= rs) & (t < re)
        assert rgb_equal[hidden].all()
        assert not ar['object_masks'][hidden, 1].any() and not br['object_masks'][hidden, 1].any()
        bounds = shared_output_bounds(a['xyz'], b['xyz'])
        rgb_delta = (ar['rgb'].astype(np.float64)-br['rgb'].astype(np.float64))/255
        rgb_mse = np.mean(rgb_delta[:, 1]**2, axis=(1, 2, 3))
        oracle_mse = np.mean(rgb_delta[:, 0]**2, axis=(1, 2, 3))
        different_pixels = np.any(ar['rgb'][:, 1] != br['rgb'][:, 1], axis=-1).sum((1, 2))
        metrics = dict(material_pair_mean_distance_m=bounds['mean_point_error']*2,
                       shared_output_material_EPE_lower_bound_m=bounds['mean_point_error'],
                       shared_output_material_coordinate_MSE_lower_bound_m2=bounds['mse'],
                       board_on_pair_RGB_MSE=rgb_mse, privileged_board_off_pair_RGB_MSE=oracle_mse,
                       shared_output_board_on_RGB_MSE_lower_bound=rgb_mse/4)
        collisions = {h: collision_targets(rgb_equal, action_equal, h) for h in config['histories']}
        # Independently verify every selected window directly, including action(t).
        direct_checks = 0
        for h, mask in collisions.items():
            for target in range(h, n):
                direct = (np.array_equal(ar['rgb'][target-h:target, 1], br['rgb'][target-h:target, 1])
                          and np.array_equal(a['actions'][target-h:target+1], b['actions'][target-h:target+1]))
                assert bool(mask[target]) == direct
                direct_checks += 1
        history_reports = []
        for h, mask in collisions.items():
            eligible = (t >= release) & (t >= h)
            current = mask & eligible
            history_reports.append(dict(history=h, collision_intervals=intervals(current),
                all_collision_targets=_summary(current, metrics),
                hidden_collision_targets=_summary(current & hidden, metrics),
                qualified_reveal_collision_targets=_summary(current & reveal, metrics),
                first_post_full_target=dict(frame=stop, collision=bool(current[stop]),
                    different_RGB_pixels=int(different_pixels[stop]),
                    **{key: float(value[stop]) for key, value in metrics.items()})))
        case = dict(seed=pair['seed'], frames=n, full_interval=[start, stop],
                    qualified_reveal_interval=[rs, re], exact_RGB_intervals=intervals(rgb_equal),
                    source_hashes=hashes, direct_window_checks=direct_checks,
                    hidden_targets=_summary(hidden, metrics), qualified_reveal_targets=_summary(reveal, metrics),
                    histories=history_reports)
        report['cases'].append(case)
        for target in range(n):
            rows.append(dict(seed=pair['seed'], target_frame=target, timestamp_s=float(a['timestamps'][target]),
                board_on_RGB_equal=bool(rgb_equal[target]), action_equal=bool(action_equal[target]),
                certified_fully_hidden=bool(hidden[target]), certified_qualified_reveal=bool(reveal[target]),
                different_board_on_RGB_pixels=int(different_pixels[target]),
                **{key: float(value[target]) for key, value in metrics.items()},
                **{f'collision_H{h}': bool(mask[target]) if target >= max(h, release) else ''
                   for h, mask in collisions.items()}))
        display.append(dict(seed=pair['seed'], frames=t, rgb_mse=rgb_mse,
                            distance_mm=bounds['mean_point_error']*2000,
                            collisions=collisions, full=[start, stop], reveal=[rs, re],
                            rgb_a=ar['rgb'][:, 1], rgb_b=br['rgb'][:, 1]))
        print('AUDITED OBSERVATION COLLISIONS', pair['seed'],
              [(h['history'], h['collision_intervals']) for h in history_reports], flush=True)
    with (output/'frames.csv').open('w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    _plot(display, output)
    report.update(status='passed_source_only_identifiability_audit',
                  independent_source_pairs=len(report['cases']),
                  no_new_model_or_simulation_execution=True,
                  shared_output_assumptions='Equal-prior A/B, identical RGB+action inputs, same stochastic stream or common deterministic output, no persistent side channel. Generated latent histories need not be identical.',
                  scope='Source-only posthoc development diagnostic, not a learned model test or revised acceptance gate.')
    write_json(output/'report.json', report)


def _plot(cases, output):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from PIL import Image, ImageDraw, ImageFont

    fig, axes = plt.subplots(len(cases), 2, figsize=(11, 7), sharex=True, constrained_layout=True)
    for row, case in enumerate(cases):
        ax, bx = axes[row]
        for panel in [ax, bx]:
            panel.axvspan(*case['full'], color='#CBD5E1', alpha=.65)
            panel.axvspan(*case['reveal'], color='#BBF7D0', alpha=.5)
            panel.set_xlim(110, 229)
        ax.plot(case['frames'], case['rgb_mse'], color='#2563EB', label='Pair RGB MSE')
        ax.set_yscale('symlog', linthresh=1e-7)
        ax.set_ylabel(f"Seed {case['seed']}\nRGB MSE [0,1]")
        twin = ax.twinx()
        twin.plot(case['frames'], case['distance_mm'], color='#EA580C', label='Material distance')
        twin.set_ylabel('Pair material distance (mm)', color='#EA580C'); twin.set_ylim(0, 100)
        for i, (h, mask) in enumerate(case['collisions'].items()):
            for start, stop in intervals(mask & (case['frames'] >= 75)):
                bx.broken_barh([(start, stop-start)], (i-.3, .6), facecolors='#334155')
        bx.set_yticks(range(len(case['collisions'])), [f'H={h}' for h in case['collisions']])
        bx.set_ylim(-.7, len(case['collisions'])-.3)
        if row == 0:
            ax.set_title('Same visible image can hide different material states')
            bx.set_title('Exactly equal past RGB + action windows')
    axes[-1, 0].set_xlabel('Source target frame t'); axes[-1, 1].set_xlabel('Source target frame t')
    fig.suptitle('Existing cloth GT only | gray: fully hidden | green: qualified reappearance', fontsize=12)
    fig.savefig(output/'history_collisions.png', dpi=140); plt.close(fig)
    case = cases[0]
    frames = [126, 127, 151, 152, 185]
    canvas = Image.new('RGB', (1320, 650), 'white'); draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype('/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf', 17)
    draw.text((16, 8), 'GT inputs only: A = left-over-right; B = right-over-left (no WM prediction)', fill='#111827', font=font)
    for column, frame in enumerate(frames):
        x = 20+column*260
        diff = int(np.any(case['rgb_a'][frame] != case['rgb_b'][frame], axis=-1).sum())
        draw.text((x, 44), f'f{frame} | diff {diff}px', fill='#111827', font=font)
        for row, (label, key) in enumerate([('A', 'rgb_a'), ('B', 'rgb_b')]):
            y = 105+row*274
            draw.text((x, y-27), label, fill='#111827', font=font)
            canvas.paste(Image.fromarray(case[key][frame]).resize((248, 248), Image.Resampling.NEAREST), (x, y))
    draw.text((20, 620), 'Full interval [127,152); first post-full target 152; qualified reveal starts 185.', fill='#111827', font=font)
    canvas.save(output/'seed41000_input_contact_sheet.png')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(__doc__)
    parser.add_argument('--config', required=True); parser.add_argument('--output', required=True)
    args = parser.parse_args(); audit(args.config, args.output)
