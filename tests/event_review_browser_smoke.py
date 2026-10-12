"""Exercise review UI with synthetic clicks in an isolated browser; never create GT."""
import json
from pathlib import Path
import tempfile

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / 'results/material_identity_pilot_20261012'


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, args=['--no-sandbox'])
        context = browser.new_context(viewport={'width': 1280, 'height': 1200}, accept_downloads=True)
        page = context.new_page()
        errors = []
        page.on('pageerror', lambda e: errors.append(str(e)))
        page.goto((PACK / 'review.html').as_uri())
        page.wait_for_function('currentImage !== null')
        assert page.locator('#events option').count() == 12
        # UI is free of model outputs. Coordinates are in original working-image units.
        assert page.evaluate('pack.events.every(e => !e.predictions && !e.methods)')
        page.locator('#reviewer').fill('SYNTHETIC UI TEST — NOT GT')
        page.locator('#reviewer').blur()
        page.locator('#frame').click(position={'x': 120, 'y': 100})
        page.wait_for_function('currentImage !== null')
        xy = page.evaluate('({...label()})')
        assert xy['state'] == 'visible' and xy['x'] > 0 and xy['y'] > 0
        page.locator('#confirmed').check()
        page.locator('#next').click()
        page.wait_for_function('currentImage !== null')
        page.locator('#state').select_option('ambiguous')
        assert not page.locator('#confirmed').is_checked()
        assert page.evaluate('label().x === null && label().y === null')
        with page.expect_download() as download:
            page.locator('#save').click()
        data = json.loads(Path(download.value.path()).read_text())
        assert data['events'][0]['labels'][0]['state'] == 'visible'
        assert data['events'][0]['labels'][1]['state'] == 'ambiguous'
        assert all(not e.get('confirmed') for e in data['events'])
        page.reload()
        page.wait_for_function('currentImage !== null')
        assert page.evaluate('rec().labels[rec().anchor].state') == 'visible'
        # Backups can be round-tripped, but a different pack is rejected.
        with tempfile.TemporaryDirectory() as directory:
            backup = Path(directory) / 'synthetic.json'
            backup.write_text(json.dumps(data))
            page.locator('#load').set_input_files(str(backup))
            page.wait_for_function('currentImage !== null')
            assert page.evaluate('rec().labels[rec().anchor+1].state') == 'ambiguous'
            bad = dict(data, pack_id='wrong-pack')
            invalid_backup = Path(directory) / 'wrong-pack.json'
            invalid_backup.write_text(json.dumps(bad))
            dialogs = []
            page.on('dialog', lambda d: (dialogs.append(d.message), d.accept()))
            with page.expect_event('dialog'):
                page.locator('#load').set_input_files(str(invalid_backup))
            assert dialogs
        page.locator('#events').select_option('youtube_wipe_table_e1')
        page.wait_for_function('currentImage !== null')
        assert page.evaluate('event().query.frame_id') == 102
        assert page.evaluate('event().start >= 102')
        assert not errors, errors
        browser.close()
    print('PASS: 12 events, blind inputs, pixel labeling, invalidation, export/import, persistence, stale-pack rejection, frame-102 query. Synthetic labels discarded.')


if __name__ == '__main__':
    main()
