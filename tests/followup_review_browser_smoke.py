"""Synthetic clicks only; isolated browser; exports discarded, never human GT."""
import json
from pathlib import Path
import sys
import tempfile
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'scripts'))
from build_followup_review import validate

def main():
    folder=ROOT/'results/material_identity_followup_20261012'
    pack=json.loads((folder/'pack.json').read_text())
    with sync_playwright() as p:
        browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
        page=browser.new_page(viewport={'width':1400,'height':1200},accept_downloads=True)
        errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
        page.goto((folder/'followup_review.html').as_uri());page.wait_for_function('currentImage !== null')
        assert page.locator('#windows option').count()==2
        assert page.evaluate('t')==138
        assert page.locator('#confirmed').is_disabled()
        page.locator('#frame').click(position={'x':100,'y':100});page.wait_for_function('currentImage !== null')
        assert page.evaluate('currentLabel().state')=='visible'
        page.locator('#next').click();page.wait_for_function('currentImage !== null')
        page.locator('#state').select_option('ambiguous');page.wait_for_function('currentImage !== null')
        page.locator('#jump').fill('136');page.locator('#go').click();page.wait_for_function('currentImage !== null')
        assert page.locator('#state').is_disabled()
        assert page.evaluate('currentLabel().x')==pack['previous_labels'][-1]['x']
        page.locator('#windows').select_option('wipe_reappearance_282_306');page.wait_for_function('currentImage !== null')
        assert page.evaluate('t')==282
        page.locator('#reference').select_option('last');page.wait_for_function('currentImage !== null')
        with page.expect_download() as dl:page.locator('#save').click()
        data=json.loads(Path(dl.value.path()).read_text());assert [len(w['labels']) for w in data['windows']]==[61,25]
        assert data['windows'][0]['labels'][0]['state']=='visible'
        assert data['windows'][0]['labels'][1]['state']=='ambiguous'
        assert validate(pack,data)==[]
        with tempfile.TemporaryDirectory() as tmp:
            backup=Path(tmp)/'synthetic.json';backup.write_text(json.dumps(data));page.locator('#load').set_input_files(str(backup));page.wait_for_function("records.wipe_motion_138_198.labels[138].state === 'visible'")
        # Exercise complete dense validator with synthetic labels, never saved.
        data['reviewer']='synthetic-test'
        for w in data['windows']:
            w['confirmed']=True
            for r in w['labels']:r.update(state='ambiguous',x=None,y=None)
        assert len(validate(pack,data))==2
        data['windows'][0]['labels'][0]['source_frame_id']=-1
        try:validate(pack,data)
        except ValueError:pass
        else:raise AssertionError('Wrong mapping accepted')
        page.reload();page.wait_for_function('currentImage !== null')
        assert page.evaluate('currentLabel().state')=='visible'
        assert not errors,errors
        # Clean screenshot only, remove all synthetic browser state first.
        page.evaluate('localStorage.clear()');page.reload();page.wait_for_function('currentImage !== null')
        page.screenshot(path=str(folder/'preview.png'),full_page=True)
        browser.close()
    print('Follow-up standalone UI: click/state/read-only context/export/import/persistence/provenance passed; synthetic data discarded.')
if __name__=='__main__':main()
