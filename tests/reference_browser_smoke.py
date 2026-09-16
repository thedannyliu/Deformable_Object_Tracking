"""Browser interaction checks in a fresh profile; all clicks are test fixtures, not GT."""
import csv,io,json,tempfile
from pathlib import Path
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
with sync_playwright() as p:
 browser=p.chromium.launch(headless=True,args=['--no-sandbox']);context=browser.new_context(viewport={'width':1400,'height':1000},accept_downloads=True);page=context.new_page();errors=[];page.on('pageerror',lambda e:errors.append(str(e)))
 path=ROOT/'annotations/reference_pilot/unitree_right_ep000_20to28.html';page.goto(path.as_uri(),wait_until='load',timeout=120000);page.wait_for_function('shown === 0')
 page.screenshot(path=str(ROOT/'results/reference_pilot/interface.png'),full_page=True)
 page.locator('#frame').click(position={'x':200,'y':250});page.locator('#description').fill('TEST FIXTURE point; not human reference');page.locator('#description').blur();page.locator('#lock').click();assert page.locator('#stage').inner_text().startswith('②')
 with page.expect_download() as dl:page.locator('#exportQueries').click()
 queries=json.loads(Path(dl.value.path()).read_text());assert queries[0]['x']==200 and queries[0]['y']==250
 page.locator('#nextSample').click();page.wait_for_function('shown === 6');page.locator('#zoom').select_option('1.5');page.locator('#frame').click(position={'x':300,'y':375})
 assert page.evaluate('state.records["p0:6"].x')==200
 page.locator('#nextSample').click();page.wait_for_function('shown === 12');page.locator('[data-state=occluded]').click();page.locator('#nextSample').click();page.wait_for_function('shown === 18');page.locator('[data-state=ambiguous]').click()
 with page.expect_download() as dl:page.locator('#exportCsv').click()
 rows=list(csv.DictReader(io.StringIO(Path(dl.value.path()).read_text())));assert len(rows)==3 and rows[0]['x']=='200' and rows[1]['x']=='' and rows[2]['visibility_labeled']=='false'
 page.locator('#undo').click();assert page.evaluate('Object.keys(state.records).length')==2
 page.reload(wait_until='load',timeout=120000);page.wait_for_function('shown === state.frame');assert page.evaluate('Object.keys(state.records).length')==2
 # Second annotator only receives query definitions and starts with no labels.
 with tempfile.TemporaryDirectory() as d:
  q=Path(d)/'queries.json';q.write_text(json.dumps(queries));page.locator('#annotator').fill('annotator_B');page.locator('#newSession').click();page.locator('#file').set_input_files(str(q));page.wait_for_function('state.locked === true');assert page.evaluate('Object.keys(state.records).length')==0
  bad=json.loads(json.dumps(queries));bad[0]['clip_id']='wrong_clip';q.write_text(json.dumps(bad));page.locator('#file').set_input_files(str(q));page.wait_for_function('document.getElementById("notice").textContent.includes("匯入失敗")');assert page.evaluate('state.queries[0].clip_id')==queries[0]['clip_id']
 assert not errors,errors
 browser.close();print('PASS: query selection/lock/export, sparse navigation, zoom coordinate mapping, visibility masks, undo, persistence, annotator isolation, mismatched import rejection. No human reference generated.')
