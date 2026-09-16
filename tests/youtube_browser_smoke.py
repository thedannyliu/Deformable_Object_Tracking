"""External-frame browser checks; temporary profile/downloads are not human labels."""
import csv, io, json, tempfile, zipfile
from pathlib import Path
import numpy as np
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
    browser=p.chromium.launch(headless=True,args=['--no-sandbox'])
    context=browser.new_context(viewport={'width':1600,'height':1100},accept_downloads=True)
    page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
    for name in ['cloth','wipe_table','hoodie','pant']:
        clip='youtube_'+name
        rgb=np.load(ROOT/'data/youtube_prepared'/clip/'rgb.npy',mmap_mode='r')
        for t in [0,len(rgb)//2,len(rgb)-1]:
            asset=ROOT/'annotations/youtube/frames'/clip/f'{t:06d}.webp'
            assert np.array_equal(np.asarray(Image.open(asset).convert('RGB')),rgb[t])
        page.goto((ROOT/'annotations/youtube'/f'{clip}.html').as_uri())
        page.wait_for_function('shown === 0')
        assert page.evaluate('[canvas.width,canvas.height]')==[960,540]
        page.locator('#slider').evaluate('(el) => {el.value=el.max;el.dispatchEvent(new Event("input"))}')
        page.wait_for_function('shown === T-1')
        page.locator('#gotoQuery').click();page.wait_for_function('shown === 0')
    # Exercise p0 -> p1, retained records, visibility masks and exported working coordinates.
    for x in [200,400]:
        page.locator('#frame').click(position={'x':x,'y':200})
        page.locator('#description').fill('TEST FIXTURE; not reference');page.locator('#description').blur()
    page.locator('#lock').click()
    page.locator('#points button').first.click()
    page.locator('#nextSample').click();page.wait_for_function('shown === 6')
    page.locator('#zoom').select_option('1.5')
    page.locator('#frame').click(position={'x':300,'y':300})
    assert page.evaluate('state.records["p0:6"].x')==200
    page.locator('#nextPoint').click();page.wait_for_function('shown === 0 && state.selected === 1')
    assert page.evaluate('Object.keys(state.records).length')==1
    page.locator('#nextSample').click();page.wait_for_function('shown === 6')
    page.locator('[data-state=ambiguous]').click()
    with page.expect_download() as dl:page.locator('#exportCsv').click()
    rows=list(csv.DictReader(io.StringIO(Path(dl.value.path()).read_text())))
    assert len(rows)==2 and rows[0]['x']=='200' and rows[1]['visibility_labeled']=='false'
    assert rows[0]['source_frame_id']=='6'
    with page.expect_download() as dl:page.locator('#exportQueries').click()
    queries=json.loads(Path(dl.value.path()).read_text())
    assert all(q['clip_id']=='youtube_pant' for q in queries)
    with tempfile.TemporaryDirectory() as temp:
        q=Path(temp)/'queries.json';q.write_text(json.dumps(queries))
        page.locator('#annotator').fill('browser_test_B');page.locator('#newSession').click()
        page.locator('#file').set_input_files(str(q));page.wait_for_function('state.locked')
        assert page.evaluate('Object.keys(state.records).length')==0
        # Extract a real download package and check that relative image paths survive.
        with zipfile.ZipFile(ROOT/'annotations/youtube/youtube_wipe_table_browser.zip') as z:z.extractall(temp)
        page.goto((Path(temp)/'youtube_wipe_table/youtube_wipe_table.html').as_uri())
        page.wait_for_function('shown === 0')
        page.locator('#slider').evaluate('(el) => {el.value=el.max;el.dispatchEvent(new Event("input"))}')
        page.wait_for_function('shown === T-1')
    assert not errors,errors
    browser.close()
print('PASS: four external-frame pages, exact RGB samples, last-frame loading, next-point navigation, zoom/export, query import, extracted offline ZIP. No human reference generated.')
