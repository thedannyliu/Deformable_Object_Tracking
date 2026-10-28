"""Consolidate verified GT/codec updates into a versioned, local weekly deck.

No model/data execution. Original decks/media are read-only; LATEST is published
separately after independent checks and visual review.
"""
from copy import deepcopy
from pathlib import Path
import hashlib
import io
import json
import os
import re
import zipfile

from lxml import etree
from pptx import Presentation
from pptx.oxml.ns import qn
from pptx.opc.constants import RELATIONSHIP_TYPE as RT

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'results/weekly_progress_20261027_v7'
DOC = ROOT/'docs/presentations/weekly_20261027/v7'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_json(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n')


def normalize(text):
    return ' '.join(text.split())


def sections(path):
    parts = re.split(r'(?m)^## 第\s*(\d+)\s*頁｜([^\n]+)\n', path.read_text())
    result = [(int(parts[i]), parts[i+1].strip(), parts[i+2].strip()) for i in range(1, len(parts), 3)]
    assert [r[0] for r in result] == list(range(1, len(result)+1)), path
    return result


def replace_text(shape, body):
    """Keep paragraph/run formatting and geometry while replacing plain text."""
    tf = shape.text_frame
    template = deepcopy(tf.paragraphs[0]._p)
    properties = template.find(qn('a:r'))
    properties = properties.find(qn('a:rPr')) if properties is not None else None
    for p in list(tf._txBody):
        if p.tag == qn('a:p'):
            tf._txBody.remove(p)
    for line in body.split('\n'):
        p = deepcopy(template)
        for child in list(p):
            if child.tag != qn('a:pPr'):
                p.remove(child)
        run = etree.SubElement(p, qn('a:r'))
        if properties is not None:
            run.append(deepcopy(properties))
        etree.SubElement(run, qn('a:t')).text = line
        tf._txBody.append(p)


def clone_slide(prs, source):
    target = prs.slides.add_slide(prs.slide_layouts[6])
    assert len(target.shapes) == 0
    mapping = {}
    for shape in source.shapes:
        element = deepcopy(shape._element)
        for node in element.iter():
            for attribute, old_id in list(node.attrib.items()):
                if not attribute.startswith('{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'):
                    continue
                if old_id not in mapping:
                    rel = source.part.rels[old_id]
                    if rel.reltype == RT.IMAGE:
                        part = prs.part.package.get_or_add_image_part(io.BytesIO(rel.target_part.blob))
                        mapping[old_id] = target.part.relate_to(part, RT.IMAGE)
                    elif rel.is_external:
                        mapping[old_id] = target.part.relate_to(rel.target_ref, rel.reltype, is_external=True)
                    else:
                        raise ValueError(f'Unsupported imported relationship {rel.reltype}')
                node.set(attribute, mapping[old_id])
        target.shapes._spTree.insert_element_before(element, 'p:extLst')
    target.notes_slide.notes_text_frame.text = source.notes_slide.notes_text_frame.text
    return target


# Exact plain-text changes only; charts, tables, movies and their numeric values
# are retained. The natural-baffle blue predicate is NOT extrapolated to legacy
# no-board color-IoU results.
CHANGES = {
    12: {'Simulation dynamics were trained from scratch; baseline visual competence did not pass review.':
         'Legacy models use scratch or pretrained-init + FT; clean native quality remains unvalidated.'},
    15: {'Reliable negative evidence for these checkpoints and readouts.':
         'Negative for these checkpoints; clean quality unvalidated.'},
    17: {'GT → AE → One-step → Open-loop. Fix basic dynamics before attributing failure to memory.':
         'GT → AE → One-step → Open-loop. Check codec and clean dynamics before memory.'},
    18: {'GT → AE → One-step → Open-loop. Fix basic dynamics before attributing failure to memory.':
         'GT → AE → One-step → Open-loop. Check codec and clean dynamics before memory.'},
    20: {'Prerequisite: meaningful GT interaction and a competent clean baseline. New results are not included yet.':
         'GT diagnostics are included; learned natural-memory A/B/C remains untested.'},
    26: {'18/18 modules trained; full evaluation unfinished. One source/kind, 3 timing repeats, H200; decoder dominates.':
         '18 fits; 14,702/19,800 cases saved. Evaluation incomplete. Cost: one source/kind, 3 repeats, H200.'},
    27: {'Rigid improves on these sources; rope object IoU declines in all three.':
         'Legacy color IoU rises for rigid and falls for rope on three sources per kind.',
         'Color IoU; higher is better. Tool: GT-present frames only; N/A = no orange GT. One source/regime, one seed.':
         'Legacy color-overlap diagnostic, not photorealism or a clean-generation pass. Tool: GT-present only; N/A = no GT.'},
    30: {'Query-ray coverage still requires pixel/depth rendering verification.':
         'Query coverage alone is insufficient; pixel and material-ray checks follow.'},
    31: {'0 / 8 material points visible\nin the late saved frames.':
         '0 / 8 under the original depth proxy\nin the late saved frames.'},
    32: {'Natural rope GT passes stronger development gates': 'Natural rope GT: original development gate',
         'Return area ≥ half the initial median; ≥4 known-visible queries.':
         'Original gate: return area ≥ half the initial median; ≥4 raster known-visible points.',
         'Rigid and six other rope development cases still fail; all retained.':
         'Original flags retained. Raster confidence and continuous material visibility differ.'},
    33: {'20 return frames | ≥5/8 points': '20 return frames | ≥5/8 raster points',
         '13 return frames | ≥7/8 points': '13 return frames | ≥7/8 raster points',
         '23 return frames | ≥4/8 points': '23 return frames | ≥4/8 raster points',
         'Both panels are physical GT. Codec, clean dynamics, and causal memory tests are subsequent gates.':
         'Physical GT; counts use the original raster rule. Observed-frame codec gains do not validate native dynamics.'},
    40: {'Same scene / initial state / post-release actions. Opposite material-layer order persists. Three development pairs.':
         'Three GT pairs; no learned cloth model. Later reveal already supplies distinguishing observations.'},
}

EXTRA_ZH = {
    12: '補充目前已完成的初始化對照：另外兩個 fit 使用 released rope dynamics 初始化後再做 simulation fine-tuning，仍不是原封不動的官方權重。後面第27–29頁會把這個條件與 scratch 分開。新自然場景 decoder-only fit 只改善當前 RGB 重建，也不能替代 clean native dynamics。',
    15: '這張主要數字是對所有八個固定材料點計分，不以 visibility 篩掉位置誤差。後續發現的 raster confidence／geometry phase 問題不會改寫這些已保存的 all-point 數值，但 visibility 分層與 recovery eligibility 必須另行校準。這裡也沒有新的自然遮擋 memory 結論。',
    16: '這裡的 mask 結束是原 simulation conditioning flag 的事件；native 之後沒有讀入新的真實 RGB，不能把它當成 reobservation recovery。主要位置數字仍保留原固定點與 clipping 定義；visibility-dependent eligibility 的限制在第47–48頁交代。',
    17: '後來在另一批自然遮擋板資料中，decoder-only 適配確實改善當前 RGB 重建；那是不同資料／checkpoint 的 privileged AE 診斷，不能用來宣稱本頁的 open-loop dynamics 已修好。',
    18: '這支影片屬於舊 simulation 模型，和官方實拍 PushT released weights 的 clean／partial／full 影片分開。後面的 codec 改善也是當前影像重建，沒有替這個 native forecast 通過品質門檻。',
    25: '本頁 EPE 對所有固定點計分；新 reference 診斷沒有重算這些模型輸出。Visibility accuracy、可見／不可見分層與15-frame recovery eligibility 則依賴舊 depth proxy，需另行校準。',
    26: '最新 filesystem census 記錄14,702／19,800個完成 manifests，尚缺5,098；這是case數，不是獨立scene數，也不是本次重新驗證全部大型prediction arrays。三種方法的18個2000-update fits有artifact證據；原 enclosing Slurm job有後續失敗者，因此不能說所有原始job都成功。',
    27: '此處三個 rope 下降與三個 rigid 上升指的是 legacy 無板場景的 color IoU，數字保留。第44頁的灰藍遮擋板 readout confound 來自另一個 natural domain，不能拿那個問題撤銷本頁的數值方向。兩者都不構成 photorealism 或完整物理品質的驗收。',
    28: '這三支屬於 legacy 無板資料；表中的 color IoU 是原數值，不能把後來 natural board 場景的藍色閾值問題直接套到這裡。Native 動力學仍需獨立品質驗收，低 IoU 也不是 memory-capacity 測量。',
    29: '提高的是這三個 legacy sources 的顏色 overlap，不是材料身分或 photorealism。Pretrained-init 模型已微調、共享適配 codec，和未改動的官方實拍 checkpoint 分開。',
}

REWRITE_ZH = {
    20: '''**這頁要傳達：**A／B／C 的研究問題保持原範圍；目前完成的是部分 GT 與介面診斷，不是自然 memory 測試全數完成。

Experiment A 固定 initial scene、actions 與 sampling seed，只改 full／short／corrupted history，以及能跨越遮擋期的 persistent pre-occlusion memory。單次插入 anchor 不等於持久保存。

Experiment B 使用左右相反的 cloth fold，讓遮擋中的整張 RGB 與共同 actions 相同，但固定材料配置不同。三組 GT pair 已驗收；仍沒有 learned cloth model 的正確預測、memory swap、sham 或 held-out 成績。後面第46頁也顯示，九張真實觀測會在隱藏期失去區分力，而充分露出後已重新得到線索，所以不能只評後段 recovery。

Experiment C 比較 implicit history、global recurrent state 和顯式材料狀態。舊 FF／GRU／slots 已有 fits，但完整 p／v／feature／confidence 更新機制與公平改善結論尚未完成。

共同前提是 calibrated physical GT、可分開量測的 partial／full，以及合格的 clean native WM。新資料的當前影像 AE 重建改善，不代表未來預測已通過。本輪新增的五頁補充會在第44–48頁交代這些進展與限制；新 from-scratch 計畫仍只在 survey，等待確認。''',
    30: '''**這頁要傳達：**這張表保留早期物理／query-ray 開發結果；它只驗收被列出的門檻。

先確認固定材料點真的有位移、rope 有形變，且相機到八個 query 的線段會經過遮擋板。工具、動作時差與 solver 設定在 development sources 開發，失敗也保留。

這個階段的 query coverage 不是整個物體的像素遮擋率，也不是每個材料點的真實可見性。後面的 V4 假重現與 V5 像素／depth gate，就是為了檢查這項缺口。更晚的獨立材料射線與 MSAA 校準，又指出 raster confidence 不能直接等同於連續材料 visibility。

因此表中通過數字維持原定義，不追認為新的完整資料驗收，更不是 learned model 成功數。Rigid V7 也只能按其原門檻保留 FAIL，再另看後續量測診斷。''',
    31: '''**這頁要傳達：**遮擋百分比歸零，仍可能只剩極少可見物體，不能直接叫作有效重現。

兩欄都是同一保存物理 state 的 GT：左欄移除板子，右欄保留板子。V4 後段只剩一到兩個 rope pixels，而這些剩餘 pixels 沒被板子覆蓋，所以 board-relative fraction 可以是零；工具仍擋住大部分物體。

保存的 primary depth-visibility proxy 也報0／8。這個數值保留為原規則的輸出，不是獨立精確材料 ray 的結果；V4 沒有保存足夠 depth samples 供該項重新計算。後來發現的 MSAA／confidence 問題更提醒我們，不應把這個 proxy 直接叫作真實材料 visibility。

物體面積只剩1–2pixels本身已足以否定這個弱 reappearance endpoint。後續把 reference area、連續區間、固定點與隱藏運動條件分開檢查。這是 GT 場景診斷，不是 IWS memory 失敗。''',
    32: '''**這頁要傳達：**保留 V5 三個 rope development sources 的原始通過紀錄，並清楚說明可見點使用舊 raster confidence 規則。

原 full gate 要求 board-off reference 至少20pixels，且至少99%被板子遮住。原 return gate 要求 reference 面積至少是前32幀中位數的一半、至少20pixels，以及至少4個 raster known-visible 點，連續至少10幀。三來源原 return 長度20／13／23幀，最小面積93／89／87pixels，原可用點至少5／7／4。

原完整遮擋區間內平均點位移約146／219／208mm，pair-distance change約21／32.9／32.8mm。這些位移與形變數字保留，不因後來的 visibility 診斷改分。

後續獨立材料 ray 核對指出，保存 depth samples 重算正確，不等於它們是精確物理 visibility；取樣與 confidence band 會改變可用點數。因此原 flags、數字與失敗 cases 全部保留，但新 reference 仍需分開定義 ray visibility、raster confidence 與 pixel coverage。

目前只能說這些 development 場景具備已量測的隱藏運動與原門檻結果。當前影像 decoder 適配在16個驗證來源改善，clean native dynamics 與正式 A／B／C 仍未驗收。''',
    33: '''**這頁要傳達：**三部影片全是 physical GT；字幕點數依原 raster known-visible 規則，不是新模型成果。

每支左欄 board-off、右欄 board-on，使用同一保存軌跡。藍色是 rope、橘色是推板、灰藍色是固定視覺遮擋板。先看32幀前史，再看工具推動時的隱藏運動與形變，最後看撤離後露出的物體面積。

影片10FPS對應0.1秒保存間隔。三來源全保留，沒有挑最好的一支。20／13／23幀與5／7／4點是原 gate／depth-confidence 定義；後續 ray／MSAA 校準另列第47頁，沒有回寫此影片或字幕。

這不是 IWS 已成功生成 GT。後面第44–45頁的 current-image codec 重建改善也是 privileged AE，不能替 native forecast 通過未來動力學驗收。Rigid 與 cloth 的新 reference／clean model、以及真正的 memory 比較仍須各自完成。''',
}

EN_SCOPE = {
    12: 'Legacy models include scratch dynamics and pretrained-initialized simulation fine-tuning. None is an unchanged released natural-scene WM. Current-image decoder adaptation is separate from native clean forecasting.',
    15: 'These primary errors retain all eight fixed material points. Later geometry/visibility calibration does not rewrite these all-point numbers; visibility strata and recovery eligibility need separate validation. Clean visual competence and general memory capacity are unproven.',
    16: 'The old mask ending is an announced conditioning-bit event, without new real RGB after frame31; this is not sensor-based reobservation recovery.',
    17: 'Check codec and clean native dynamics separately. Later natural-scene current-image AE gains do not repair this legacy open-loop forecast.',
    18: 'This legacy simulation model is separate from the unchanged released real PushT checkpoint. Current-image reconstruction does not validate native dynamics.',
    20: 'GT and input-interface diagnostics are now included. Learned natural-occlusion A/B/C remain unfinished; from-scratch survey approval is still pending.',
    25: 'All-point primary position errors retain their original definition; visibility-based strata and15-frame eligibility need calibration.',
    26: 'A metadata census records14,702 of19,800 cases and5,098 missing. This is not a fresh full prediction-array/numeric recertification. Fit artifacts do not imply all enclosing Slurm jobs succeeded.',
    27: 'This no-board legacy color-IoU comparison is distinct from the natural gray-blue baffle calibration. Do not revoke these numerical directions using the other-domain confound; do not interpret them as photorealism or clean-native admission.',
    28: 'Legacy no-board color-IoU diagnostics only; the natural-baffle blue-threshold confound is a different domain.',
    29: 'Color overlap improves on three development sources, not material identity or photorealism. The model was fine-tuned and is not the unchanged released model.',
    30: 'Historical query-level gate results only; pixel coverage, exact material visibility and raster confidence are separate checks.',
    31: 'The0/8 value is the saved original depth proxy, not independently verified exact material visibility. The1-2object-pixel reference is independently insufficient for usable reappearance.',
    32: 'Original V5 gate flags/counts are retained. Raster known-visible counts are not exact material ray visibility; updated reference validation and competent native dynamics remain missing.',
    33: 'All videos and original counts are unchanged; point counts refer to the original raster confidence rule. Current-image AE improvements are not future prediction.',
    40: 'Later source-only analysis finds H9 observation/action collisions for targets136-152, but only one RGB target pixel differs at152; qualified reveal already has different recent observations. No learned cloth-memory result follows.',
}

REWRITE_EN = {
    20: 'A/B/C remain research requirements, not completed natural-memory tests. A fixes scene/actions/random stream and changes history admission. B now has three validated matched-cloth GT pairs, but no learned cloth model, swaps or held-out result. C has18 simplified FF/GRU/slots fits but neither complete evaluation nor fullp/v/feature/confidence memory. The source-only H9 collision analysis and codec/visibility calibration follow on slides44-48. Prerequisites remain calibrated GT and a competent clean native WM. New from-scratch training is held pending survey confirmation.',
    30: 'This page retains historical physics/query-coverage development measurements. Query rays crossing the board do not establish whole-object pixel coverage or exact material visibility. Later V4/V5 pixel diagnostics and independent material-ray/MSAA checks are separate. Pass flags refer only to the original listed gate; they are not learned-model successes or revised reference admission.',
    31: 'Both panels are physical GT. A board-relative occlusion fraction of zero can coexist with just1-2reference object pixels when tools still obscure nearly everything. The0/8 figure is the saved primary depth proxy; V4 did not save the depth samples needed to recompute it, and it is not an independently verified exact-ray label. The tiny reference area itself invalidates usable reappearance. Original scores and failures remain; this is not an IWS-memory result.',
    32: 'These are the original V5 three-source rope gate results. Full pixel occlusion requires99percent coverage and at least20reference pixels. Original return requires half-prefix-median area, at least20pixels, at least4raster-known-visible points and10consecutive frames. Recorded return lengths20/13/23andpoint minima5/7/4are retained. Independent saved-depth arithmetic was correct; subsequent ray/MSAA calibration shows that raster confidence and material visibility differ. No gate flags are rewritten. Hidden motion/deformation measurements remain, current-image codec gains are separate, and competent clean native dynamics and formalA/B/C are unvalidated.',
    33: 'All three movies are unchanged physical GT, with board-off/on views of the same states at10Hz. Original return lengths20/13/23andpoint minima5/7/4use the original raster rule, not a newly certified physical-visibility reference. Later current-image AE improvements do not validate future dynamics. No learned-memory prediction is shown here.',
}


def main():
    assert not OUT.exists() and not DOC.exists()
    latest_path = ROOT/'docs/presentations/weekly_20261027/LATEST.json'
    latest = json.loads(latest_path.read_text()); assert latest['version'] == 'v6'
    base = ROOT/latest['pptx']; base_validation = json.loads((ROOT/latest['validation']).read_text())
    assert sha(base) == base_validation['pptx_sha256']
    source_paths = [base, ROOT/latest['chinese_speaker_notes'], ROOT/latest['validation']]
    sources = []
    for entry in latest['addenda']:
        path = ROOT/entry['pptx']; validation_path = ROOT/entry['validation']
        validation = json.loads(validation_path.read_text()); assert sha(path) == validation['pptx_sha256']
        notes = ROOT/entry['chinese_speaker_notes']; entries = sections(notes)
        assert len(entries) == entry['slides']
        sources.append((entry, Presentation(path), entries))
        source_paths.extend([path, validation_path, notes])
    assert [len(p.slides) for _, p, _ in sources] == [2, 1, 2]
    census_path = ROOT/'docs/experiments/2026-10-27-world-memory/acceptance_20261028/legacy_memory_census.json'
    census = json.loads(census_path.read_text())
    assert (census['present_completed_cases'], census['expected_cases'], census['missing_cases']) == (14702, 19800, 5098)
    source_paths.append(census_path)
    before = {str(p.relative_to(ROOT)): sha(p) for p in source_paths}
    OUT.mkdir(); DOC.mkdir()
    prs = Presentation(base); assert len(prs.slides) == 45
    old_slides = list(prs.slides); old_xml = [s._element.xml for s in old_slides]
    old_tables = [[[[c.text for c in row.cells] for row in sh.table.rows] for sh in s.shapes if sh.has_table] for s in old_slides]
    old_notes = sections(ROOT/latest['chinese_speaker_notes']); assert len(old_notes) == 45
    bodies = [(title, body) for _, title, body in old_notes[:43]]
    corrections = []
    for number, replacements in CHANGES.items():
        slide = old_slides[number-1]
        for previous, current in replacements.items():
            matches = [sh for sh in slide.shapes if sh.has_text_frame and sh.text == previous]
            assert len(matches) == 1, (number, previous, len(matches))
            sh = matches[0]; replace_text(sh, current)
            corrections.append(dict(original_page=number, previous=previous, current=current,
                                    shape_id=sh.shape_id, reason='Scope/calibration update; original numeric tables and media retained'))
            if normalize(bodies[number-1][0]) == normalize(previous):
                bodies[number-1] = (current, bodies[number-1][1])
    for number, body in REWRITE_ZH.items():
        bodies[number-1] = (bodies[number-1][0], body)
    for number, extra in EXTRA_ZH.items():
        bodies[number-1] = (bodies[number-1][0], bodies[number-1][1]+'\n\n**本次驗證範圍：**'+extra)
    title, body = bodies[39]
    bodies[39] = (title, body+'\n\n**Endpoint補充：**第46頁來源分析核對H9的RGB/actions在目標136–152相同，但152只差一個目標像素；185之後近期RGB已不同。後段恢復不能單獨歸因於遮擋前memory。')
    for number, scope in EN_SCOPE.items():
        slide = old_slides[number-1]
        original = slide.notes_slide.notes_text_frame.text
        slide.notes_slide.notes_text_frame.text = REWRITE_EN.get(number, original+'\n\nVerified calibration scope update: '+scope)
    blank_ids = list(prs.slides._sldIdLst)[-2:]
    imported = []; imported_layout_updates = []
    for entry, presentation, entries in sources:
        for index, source in enumerate(presentation.slides):
            target = clone_slide(prs, source)
            number = 44+len(imported)
            for sh in target.shapes:
                if sh.has_text_frame and sh.text.strip().isdigit() and sh.left > 11.8*914400 and sh.top > 6.9*914400:
                    replace_text(sh, str(number))
            title, body = entries[index][1:]
            if number == 44:
                previous = 'The original blue threshold also selects the gray-blue occluder; source RGB is the calibration control.'
                current = 'Natural rope + gray-blue board | Separate from the legacy no-board comparison on slides27–29.'
                matches = [sh for sh in target.shapes if sh.has_text_frame and sh.text == previous]
                assert len(matches) == 1; replace_text(matches[0], current)
                body = '本頁使用natural rope／gray-blue board資料，和第27–29頁legacy無板的color-IoU比較分開。\n\n'+body
            if number in [44, 45]:
                concise = {
                    'Original scores retained. New geometry-ROI errors are post-hoc diagnostics, not a replacement pass gate.':
                        'Original scores retained. ROI errors are post-hoc; no replacement pass gate.',
                    'Frozen encoder + image normalizer': 'Encoder stays frozen',
                    '2,560 latent frames: exact equality\n488 decoder tensors changed\nVisible-rope RGB error: 24.5x lower':
                        '2,560 latent frames identical\nImage normalization identical\n488 decoder tensors changed\nVisible-rope MSE: 24.5x lower',
                }
                for sh in target.shapes:
                    if not sh.has_text_frame:
                        continue
                    if sh.text in concise:
                        previous = sh.text; replace_text(sh, concise[previous])
                        imported_layout_updates.append(dict(page=number, shape_id=sh.shape_id,
                            previous=previous, current=sh.text, reason='Shorter wording avoids wrapping; same data/claim'))
                    if sh.top > 7*914400 and sh.height < .25*914400:
                        sh.text_frame.margin_top = 0; sh.text_frame.margin_bottom = 0
                        imported_layout_updates.append(dict(page=number, shape_id=sh.shape_id,
                            reason='Remove internal vertical footer margins; outer geometry and font size unchanged'))
            # Resolve any source-document relative links at the new destination.
            def relink(match):
                link = match.group(1)
                if '://' in link or link.startswith('#'): return match.group(0)
                path, marker, fragment = link.partition('#')
                absolute = (ROOT/entry['chinese_speaker_notes']).parent/path
                return ']('+os.path.relpath(absolute, DOC)+(marker+fragment if marker else '')+')'
            body = re.sub(r'\]\(([^)]+)\)', relink, body)
            bodies.append((title, body))
            imported.append(dict(page=number, source=entry['pptx'], source_page=index+1,
                                 title=title, source_image_hashes=[hashlib.sha256(rel.target_part.blob).hexdigest()
                                 for rel in source.part.rels.values() if rel.reltype == RT.IMAGE]))
    assert len(imported) == 5 and len(prs.slides) == 50
    for sid in blank_ids:
        prs.slides._sldIdLst.remove(sid); prs.slides._sldIdLst.append(sid)
    for number, original_number in [(49, 44), (50, 45)]:
        for sh in prs.slides[number-1].shapes:
            if sh.has_text_frame and sh.text.strip() == str(original_number) and sh.left > 11.8*914400 and sh.top > 6.9*914400:
                replace_text(sh, str(number))
    bodies += [(title, body) for _, title, body in old_notes[43:]]
    target = OUT/'Weekly_Progress_EN.pptx'; prs.save(target)
    check = Presentation(target); assert len(check.slides) == len(bodies) == 50
    for i, (title, _) in enumerate(bodies):
        assert sum(normalize(sh.text) == normalize(title) for sh in check.slides[i].shapes if sh.has_text_frame) == 1, (i+1, title)
    unchanged = []
    for i in range(43):
        assert [[ [c.text for c in row.cells] for row in sh.table.rows] for sh in check.slides[i].shapes if sh.has_table] == old_tables[i]
        if i+1 not in CHANGES:
            assert check.slides[i]._element.xml == old_xml[i], i+1
            unchanged.append(i+1)
    for i, old_index in [(48, 43), (49, 44)]:
        assert not any(sh.has_table or sh.shape_type in [13, 16] for sh in check.slides[i].shapes)
        assert normalize(bodies[i][0]) == normalize(old_notes[old_index][1])
    for info in imported:
        image_hashes = {hashlib.sha256(rel.target_part.blob).hexdigest() for rel in check.slides[info['page']-1].part.rels.values() if rel.reltype == RT.IMAGE}
        assert set(info['source_image_hashes']) <= image_hashes
    with zipfile.ZipFile(base) as old, zipfile.ZipFile(target) as new:
        assert new.testzip() is None and len(new.namelist()) == len(set(new.namelist()))
        for name in old.namelist():
            if name.startswith('ppt/media/'):
                assert old.read(name) == new.read(name), name
        movies = [n for n in new.namelist() if n.startswith('ppt/media/') and n.endswith('.mp4')]
        assert len(movies) == 38
    assert before == {name: sha(ROOT/name) for name in before}
    zh = '# Weekly progress V7：50頁繁體中文講稿\n\n合併已驗證的codec2頁、cloth1頁、visibility／geometry2頁；最後49／50頁保留給你的demo。原數字與38支影片保留，校準範圍與未完成項目另有明確說明。從零訓練仍等待survey確認。\n\n'
    en = '# Weekly progress V7: English speaker notes\n\n50slides; verified GT/codec diagnostics are not new learned-memory results.\n\n'
    for i, ((title, body), slide) in enumerate(zip(bodies, check.slides), 1):
        zh += f'## 第 {i} 頁｜{title}\n\n{body.strip()}\n\n'
        en += f'## Slide {i} | {title}\n\n{slide.notes_slide.notes_text_frame.text.strip()}\n\n'
    (DOC/'SPEAKER_NOTES_zh_TW.md').write_text(zh); (DOC/'SPEAKER_NOTES_EN.md').write_text(en)
    write_json(DOC/'SOURCE_MANIFEST.json', dict(inputs=before, main_base=latest['pptx'], imported=imported,
        previous_latest=latest, builder_sha256=sha(__file__), no_model_execution=True))
    write_json(DOC/'SLIDE_CORRECTIONS.json', dict(visible_changes=corrections,
        imported_layout_updates=imported_layout_updates,
        Chinese_rewritten_pages=sorted(REWRITE_ZH), Chinese_scope_added_pages=sorted(EXTRA_ZH),
        English_scope_added_pages=sorted(EN_SCOPE), English_rewritten_pages=sorted(REWRITE_EN), numeric_tables_preserved=True,
        scope='Original observations/numbers retained; corrected interpretation and pending status, not rescoring.'))
    write_json(DOC/'VALIDATION.json', dict(status='passed_builder_structure_pending_independent_review',
        slides=50, embedded_videos=38, blank_pages_last=[49, 50], unchanged_visible_prefix_pages=unchanged,
        old_numeric_tables_exact=True, old_media_bytes_exact=True, source_decks_unchanged=True,
        imported_images_exact=True, titles_match_Chinese_sections=True, pptx_sha256=sha(target),
        base_pptx_sha256=sha(base), builder_sha256=sha(__file__),
        native_Office_playback='not available; no native-render claim', full_E0_E6_goal_complete=False))
    print(json.dumps(dict(pptx=str(target), slides=50, embedded_videos=38,
                         corrected_pages=sorted(CHANGES), imported_pages=[44,45,46,47,48]), indent=2))


if __name__ == '__main__':
    main()
