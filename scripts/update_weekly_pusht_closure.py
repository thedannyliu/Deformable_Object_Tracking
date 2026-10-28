"""Append audited pretrained PushT closure without duplicating old media assets."""
from pathlib import Path
import hashlib
import json
import re
import zipfile

import cv2
import numpy as np
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def main():
    evidence = ROOT/'docs/experiments/2026-10-27-world-memory/pusht_pretrained_occlusion_v2'
    report = json.loads((evidence/'report.json').read_text())
    assert report['status'] == 'completed_independent_readback_and_video_decode'
    assert report['all_pretrained_tensors_unchanged'] and len(report['videos']) == 8
    for video in report['videos']: assert sha(evidence/video['path']) == video['sha256']
    base = ROOT/'results/weekly_progress_20261027_v5/Weekly_Progress_EN.pptx'
    base_sha = sha(base); prs = Presentation(base)
    original = [s._element.xml for s in list(prs.slides)[:40]]
    out = ROOT/'results/weekly_progress_20261027_v6'; out.mkdir(exist_ok=False)
    doc = ROOT/'docs/presentations/weekly_20261027/v6'; doc.mkdir(exist_ok=False)
    blanks = list(prs.slides._sldIdLst)[-2:]
    # Retain original slides until after allocation: removing them here would
    # let python-pptx reuse slide41.xml / slide42.xml part names.
    new_titles = []; new_en_notes = []; new_zh_notes = []

    def text(slide, body, x, y, width, height, size=20, color='16212D', bold=False):
        shape = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(width), Inches(height))
        tf = shape.text_frame; tf.word_wrap = True
        for i, line in enumerate(body.split('\n')):
            p = tf.paragraphs[0] if i == 0 else tf.add_paragraph(); p.text = line
            p.font.name = 'Aptos'; p.font.size = Pt(size); p.font.bold = bold; p.font.color.rgb = RGBColor.from_string(color)
        return shape

    def new(title, subtitle, en, zh):
        slide = prs.slides.add_slide(prs.slide_layouts[6])
        text(slide, 'PRETRAINED PUSHT / VERIFIED UPDATE', .65, .22, 12, .3, 12, '127F91', True)
        text(slide, title, .65, .72, 12, .7, 29, bold=True)
        text(slide, subtitle, .65, 1.49, 12, .65, 17, '64717D')
        text(slide, '28 OCT 2026 | 2 DEVELOPMENT SOURCES | 1 SAMPLING SEED', .65, 7.1, 11.5, .25, 10, '64717D')
        text(slide, str(41+len(new_titles)), 12.15, 7.1, .5, .25, 10, '64717D')
        slide.notes_slide.notes_text_frame.text = en
        new_titles.append(title); new_en_notes.append(en); new_zh_notes.append(zh)
        return slide

    def table(slide, headers, rows, y, widths, height=.43):
        shape = slide.shapes.add_table(len(rows)+1, len(headers), Inches(.65), Inches(y), Inches(sum(widths)), Inches(height*(len(rows)+1)))
        for col, width in enumerate(widths): shape.table.columns[col].width = Inches(width)
        for i, row in enumerate([headers]+rows):
            for j, value in enumerate(row):
                cell = shape.table.cell(i,j); cell.text = str(value)
                cell.fill.solid(); cell.fill.fore_color.rgb = RGBColor.from_string('127F91' if i == 0 else ('F4F7F8' if i%2 else 'FFFFFF'))
                for p in cell.text_frame.paragraphs:
                    p.font.name='Aptos'; p.font.size=Pt(15); p.font.bold=i==0
                    p.font.color.rgb=RGBColor.from_string('FFFFFF' if i==0 else '16212D')

    s = new('Official weights, explicit partial and full inputs',
        'Real PushT recordings | Camera 1 | Original 4D robot conditioning | Frozen released checkpoint',
        'Six paired P1 runs use unchanged released PushT weights on two real development episodes. Clean, partial and full masks share source frames, actions and per-frame random streams. A fixed rectangular camera mask is active at frames40 through63. The full ROI covers the whole visible T in all24masked frames; the color mask is a proxy with source-only visual review. This is synthetic timed occlusion. Prediction(t) is saved before encoding observation(t); max history9. Every pretrained parameter and buffer is unchanged. It is not a physical bridge or a memory-capacity test.',
        '這頁先交代本次已排除的工程疑慮：使用官方實拍PushT、camera1、四維機器人條件，以及完全未微調的released checkpoint。兩個development sources各跑clean、partial與full，共六組，沒有換actions或另生成不同軌跡。圖示是同一張source frame52的三種實際encoder輸入，黑色矩形只在40到63幀存在。Full在全部24幀罩住可見T，另以source-only color proxy與逐幀檢視確認；不是精確逐像素GT。下方流程強調先預測t，再讀真實RGB(t)，所以當下影像沒有洩漏進同一幀的預測。這是P1觀測更新介面與合成遮擋；不是物理橋，也沒有開始從零訓練。')
    rgb = np.load(ROOT/'data/world_memory/iws_prepared/pusht/episode_4/rgb.npy')[52]
    designs = json.loads((evidence/'manifest.json').read_text())['config']['sources'][0]
    for i, condition in enumerate(['clean','partial','full']):
        image = rgb.copy()
        if condition != 'clean':
            x0,y0,x1,y1 = designs[condition]; image[y0:y1,x0:x1] = 0
        path = out/(condition+'_input.png'); cv2.imwrite(str(path),cv2.cvtColor(image,cv2.COLOR_RGB2BGR))
        s.shapes.add_picture(str(path),Inches(.85+i*4.1),Inches(2.5),width=Inches(2.7),height=Inches(2.7))
        text(s,condition.upper(),.85+i*4.1,2.12,3.5,.35,18,bold=True)
    text(s,'Past RGB + robot conditions  →  predict t  →  observe RGB(t)  →  update history',.85,5.65,11.7,.7,21,'127F91',True)
    text(s,'All parameters / buffers unchanged. FP32 + complete math attention. Synthetic mask f40–63; H9.',.85,6.43,11.7,.45,15,'64717D')

    s = new('Input degradation reaches the image codec',
        'Matched outside-ROI RGB MSE ratios | Each row uses its own identical clean-control pixels',
        'During frames41 through63, both P1 forecast and privileged current-image AE have increased error outside the mask. The ratios are not an additive error decomposition. Frame64 mask removal is unannounced; a large frame64 forecast error is not evidence of failed memory. Frame65 is the first forecast after observing clear RGB64. Full-history forecasts retain extra short-term error there. By frame73 all H9 observations are clean and predictions exactly equal clean by the interface. Two development sources and one sampling seed do not establish population effects.',
        '上半表只評估41到63幀的ROI外像素，每一列都和相同ROI的clean版本比較。Forecast誤差增大，current-image AE也變差，表示失真不必經過dynamics就會發生，因此不能把它直接歸因於memory。AE有當下RGB，是privileged診斷，不是公平的next-frame模型競賽；兩種比率也不能相加相減來分解因果。下半表改看65幀：64幀的遮擋移除是外部事件，模型沒被告知，不能期待它提前預知；65幀才是讀過清楚RGB64後的第一個預測。Full兩來源仍有較大短期誤差。到73幀所有history均已換成乾淨觀測，輸出與clean逐bit相同，這是介面檢查，不是自主找回hidden state。')
    rows=[]
    for r in report['rows']:
        if r['condition']=='clean' or r['phase']!='masked_affected': continue
        rows.append([f"E{r['episode']} / {r['condition']}",f"{r['forecast_mse_clean_outside_roi']/r['forecast_clean_control_same_roi_mse']:.2f}x",f"{r['privileged_current_ae_mse_clean_outside_roi']/r['privileged_current_ae_clean_control_same_roi_mse']:.2f}x"])
    table(s,['Source / condition','Forecast / clean','Current AE / clean'],rows,2.22,[4.2,3.8,4.0])
    text(s,'First forecast AFTER seeing clear RGB64: f65 MSE ×1000',.65,4.65,12,.4,19,bold=True)
    post=json.loads((evidence/'post_observation_metrics.json').read_text())['rows'];rows=[]
    for ep in [4,2]:
        rows.append([f'Episode {ep}']+[f"{1000*next(r['forecast_mse'] for r in post if r['episode']==ep and r['condition']==c and r['phase']=='first_after_clear_observation'):.4f}" for c in ['clean','partial','full']])
    table(s,['Source','Clean','Partial','Full'],rows,5.17,[3.2,2.9,2.9,3.0],.4)
    text(s,'Codec / OOD sensitivity remains a confound. No memory-capacity claim.',.65,6.55,12,.4,17,'127F91',True)

    s = new('Same checkpoint, different occluded inputs',
        'GT / clean / partial / full forecasts | Mask f40–63 | Raw model outputs',
        'Both videos are complete saved source sequences and raw model predictions. There is no output mask or GT compositing. Full masks can produce implausible square and robot-like structures; partial conditions retain recognizable T appearance in inspected frames. The clean-real-domain baseline is distinct from the earlier scratch-trained simulated rope and rigid failures. The current evidence supports input sensitivity, not natural-occlusion memory failure. Detailed causal movies, coverage contact sheets, metrics and provenance are linked in the report.',
        '這頁播放兩個來源的全部預測，不挑最好幀。四欄分別是乾淨GT、clean、partial與full的P1原始預測；黑塊只加在encoder輸入，沒有加到輸出。觀察full時，模型可能生成方塊、粉紅邊緣或不合理的機械結構，partial則仍能保留可辨識T。影片第0幀是AE初始化，量化預測分數排除它。若要看模型真正用過哪些影像，請開結果文件的四欄因果影片：past RGB、prediction、GT、預測後才注入的observation。這輪已確認官方環境資料域與released權重，但不是natural bridge或memory A/B/C。下一步從零訓練仍只有survey，等你確認才會開始。')
    for i,ep in enumerate([4,2]):
        name=f'episode{ep}_all_predictions.mp4'; video=evidence/name
        cap=cv2.VideoCapture(str(video));cap.set(cv2.CAP_PROP_POS_FRAMES,64);ok,frame=cap.read();cap.release();assert ok
        poster=out/f'episode{ep}_poster.jpg';cv2.imwrite(str(poster),frame)
        text(s,f'EPISODE {ep}',.65+i*6.15,2.3,6,.35,18,bold=True)
        s.shapes.add_movie(str(video),Inches(.65+i*6.15),Inches(2.9),Inches(6),Inches(6*440/1536),poster_frame_image=str(poster),mime_type='video/mp4')
    text(s,'Full: implausible structures under the synthetic mask. Partial: smaller errors.',.65,5.25,12,.6,22,'127F91',True)
    text(s,'f64 reveal is unannounced. f65 has seen clear RGB64. By f73, H9 is entirely clean.',.65,6.13,12,.55,18,'64717D')
    for sid in blanks:
        prs.slides._sldIdLst.remove(sid)
        prs.slides._sldIdLst.append(sid)
    for number in [44,45]:
        for shape in prs.slides[number-1].shapes:
            if shape.has_text_frame and shape.text.strip() in ['41','42']:
                shape.text_frame.paragraphs[0].runs[0].text=str(number)
    target=out/'Weekly_Progress_EN.pptx';prs.save(target)
    check=Presentation(target);assert len(check.slides)==45
    assert [s._element.xml for s in list(check.slides)[:40]]==original
    for number, title in [(44,'IWS Web Demo — PushT Failure Cases'),
                          (45,'IWS Web Demo — Rope Routing Failure Cases')]:
        assert title in [shape.text for shape in check.slides[number-1].shapes if shape.has_text_frame]
    for number,title in zip([41,42,43],new_titles):
        assert title in [shape.text for shape in check.slides[number-1].shapes if shape.has_text_frame]
    for slide in list(check.slides)[40:43]:
        for shape in slide.shapes:
            assert shape.left>=0 and shape.top>=0 and shape.left+shape.width<=check.slide_width+100 and shape.top+shape.height<=check.slide_height+100
    with zipfile.ZipFile(base) as old,zipfile.ZipFile(target) as newzip:
        assert newzip.testzip() is None
        for name in old.namelist():
            if name.startswith('ppt/media/'):assert old.read(name)==newzip.read(name)
        movies=[name for name in newzip.namelist() if name.startswith('ppt/media/') and name.endswith('.mp4')]
        assert len(movies)==38
        embedded={hashlib.sha256(newzip.read(name)).hexdigest() for name in movies}
        for ep in [4,2]:assert sha(evidence/f'episode{ep}_all_predictions.mp4') in embedded
    assert sha(base)==base_sha
    oldmd=(ROOT/'docs/presentations/weekly_20261027/v5/SPEAKER_NOTES_zh_TW.md').read_text()
    parts=re.split(r'(?m)^## 第 (\d+) 頁｜([^\n]+)\n',oldmd);old_sections=[(parts[i+1],parts[i+2]) for i in range(1,len(parts),3)];assert len(old_sections)==42
    combined=old_sections[:40]+list(zip(new_titles,new_zh_notes))+old_sections[40:]
    zh='# Weekly progress V6：45頁繁體中文講稿\n\n保留V5原有40頁內容；新增41–43頁官方pretrained partial/full；最後44–45頁留給你的demo failure cases。\n\n'
    for i,(title,body) in enumerate(combined,1):zh+=f'## 第 {i} 頁｜{title}\n\n{body.strip()}\n\n'
    (doc/'SPEAKER_NOTES_zh_TW.md').write_text(zh)
    validation=dict(status='passed_versioned_pretrained_closure_update',slides=45,embedded_videos=38,preserved_prefix_slides=40,
        prefix_XML_exact=True,old_media_bytes_exact=True,blank_pages_last=[44,45],base_pptx_sha256=base_sha,pptx_sha256=sha(target),
        result_report_sha256=sha(evidence/'report.json'),post_observation_metrics_sha256=sha(evidence/'post_observation_metrics.json'),
        builder_sha256=sha(__file__),chinese_sections=45,native_Office_playback='not available; source video links provided',
        capacity_scope='One updated PPTX; no duplicate ZIP/PDF/Chinese PPTX or asset tree')
    (doc/'VALIDATION.json').write_text(json.dumps(validation,indent=2)+'\n')
    (doc/'README.md').write_text('# Weekly Progress V6\n\n45 English slides / 38 embedded videos. V5 first40 visible slides and all previous media bytes are unchanged. New41–43: official pretrained PushT clean/partial/full. Final44–45 remain your PushT/Rope personal demo pages.\n\n[English PPTX](../../../../results/weekly_progress_20261027_v6/Weekly_Progress_EN.pptx) · [45-page Chinese script](SPEAKER_NOTES_zh_TW.md) · [Experiment and videos](../../../experiments/2026-10-27-world-memory/PUSHT_PRETRAINED_OCCLUSION_V2_zh_TW.md)\n\nTo conserve space, this increment has one PPTX and Markdown script; prior V5 PDF/ZIP/Chinese-PPTX remain available in the prior delivery. Native Office playback is untested.\n')
    latest=ROOT/'docs/presentations/weekly_20261027/LATEST.json';prior=json.loads(latest.read_text())
    latest.write_text(json.dumps(dict(version='v6',slides=45,embedded_videos=38,pptx=str(target.relative_to(ROOT)),
        chinese_speaker_notes=str((doc/'SPEAKER_NOTES_zh_TW.md').relative_to(ROOT)),validation=str((doc/'VALIDATION.json').relative_to(ROOT)),
        experiment_report='docs/experiments/2026-10-27-world-memory/PUSHT_PRETRAINED_OCCLUSION_V2_zh_TW.md',
        previous_delivery=prior,update_policy='Only independently verified completed evidence; historical deliveries preserved.'),indent=2)+'\n')
    print(json.dumps(validation,indent=2))


if __name__=='__main__':main()
