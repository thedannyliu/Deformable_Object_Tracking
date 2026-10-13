"""Build a local editable progress deck, Chinese manuscript and video HTML.

No inference, GT edits or external publishing. Reuses the project's PowerPoint
and Pillow layout helpers. PDF is a static layout preview, not an Office render.
"""
import hashlib
import html
import json
import re
import shutil
import subprocess
import zipfile
from datetime import datetime, timezone
from pathlib import Path

import av
import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw
from pptx import Presentation
from pptx.util import Inches

import build_tracking_presentation as h
from build_presentation_quantitative_results import build as build_quantitative, ORDER, PUBLIC_ORDER, CLIPS, LABELS, DATASETS, table as md_table

ROOT = Path(__file__).resolve().parents[1]
DOC = ROOT / 'docs/presentations/progress_20261013'
OUT = ROOT / 'results/progress_report_20261013'
ASSETS = OUT / 'assets'
PREV = OUT / 'previews'
WHITE, INK, TEAL, MUTED, LIGHT = 'FFFFFF', '142D42', '087F83', '526575', 'F0F5F7'
CONTENT = []


def add(title, kind='columns', **kwargs):
    if kwargs.get('seconds',0):
        kwargs['seconds'] += 8  # transition / video playback allowance
    CONTENT.append(dict(title=title, kind=kind, **kwargs))


def content():
    add('Research Progress: Diagnosing Material-Point Tracking Failures',
        columns=[('01  Finer diagnostics', 'Reviewed six annotated videos by eye.\nAdded dense recovery labels.\nTested stronger trackers and controlled re-queries.'),
                 ('02  Larger-scale evidence', '72 public-GT sources; 57 held out.\nSix tracker systems + a custom four-teacher verifier.\n12 fresh assets / 96 cue-control runs.'),
                 ('03  Research direction', 'Identity persistence.\nMultiple location hypotheses.\nVerified re-detection.\nRelated work → testable next steps.')],
        takeaway='Focus: recover the original material point after deformation and temporary loss.',
        notes='這幾週我們把研究從文獻整理推進到實際問題診斷。第一，我們逐一細看自己標註的六部影片，將原地停留、錯判不可見，以及追到別的點分開，再補上密集的恢復與後續移動標註。第二，我們擴展到三個有真值的資料來源，總共七十二個來源，其中五十七個預留來源，並比較六個 tracker 系統與一個四教師 verifier。剛完成的材質線索控制還另外使用十二個新 asset、九十六次推論。第三，我們把這些證據連到身分保存、多假設位置表示，以及找回後的驗證。今天的問題不是泛泛地讓布料追蹤更準，而是形變與暫時失去可見性之後，能否找回原來的材料點。報告會依序交代人工觀察、實驗如何改變我們的判断、還要驗證的假設，最後才談方法提案。',
        source='reference/RESEARCH_RESULTS_zh_TW.md', seconds=45)

    add('Our Starting Point: Six Videos, 23 Material-Point Queries', kind='gallery',
        takeaway='Three rigid controls + three deformable cases; all six are development case studies.',
        notes='研究的起點是這六部影片，前三部是黃色方塊、格紋籃子，以及魔術方塊；後三部是紙巾放平、黑色衣服摺疊，以及抹布擦桌。總共二十三個人工 query。擦桌的 query 是原始 frame 一百零二，其餘從零開始。這些影片的重要性是讓我們找到問題，而不是提供一個足以泛化的排行榜。它們是單人標註、主要是稀疏二維真值，三個 rigid 和三個 deformable 也不是配對場景。所以我們會保留您人眼逐點觀察的細節，同時清楚區分它們與後面的計算指標。尤其初始落點、翻面後是不是同一表面，以及看不清楚的身分，不能靠模型輸出倒推真值。',
        source='reference/SIX_VIDEO_INSIGHTS_zh_TW.md', seconds=40)

    add('Human Review: Failures Also Occur on Rigid Objects',
        columns=[('Yellow block: lift onset', 'Stable while stationary.\nAfter lifting: false-hidden points, drift, and table lock.\nCoTracker3: two points stay on the table.\nBootsTAPIR: three stay behind.'),
                 ('Patterned tray: mixed outcomes', 'One visible corner freezes across models.\nAnother is tracked well.\nOcclusion and leaving the frame expose premature hiding and wrong matches.\nInitialization is a hypothesis.'),
                 ('Rubik’s cube: contrast case', 'CoTracker3 and BootsTAPIR look much better.\nVGGT + TAPIP3D still hides visible points.\nAllTracker loses one upper corner.\nColor contrast is not yet causal evidence.')],
        takeaway='Observation: motion onset and low-contrast matching matter; deformation alone cannot explain failure.',
        notes='先看 rigid 對照。黃色方塊在靜止時各模型都穩定，手臂下降時也似乎能判斷遮擋，但是一舉起來就開始失敗。您看到 CoTracker3 有兩點留在桌面、BootsTAPIR 有三點；VGGT 的可見點會被判不可見，還有點滑向方塊中間。格紋籃子更有診斷價值：同一片中有一角追得好，另一個全程可見的角卻一移動就停在原位，多個模型都類似，因此初始化或邊界混合像素值得查，但不能直接認定標錯。魔術方塊則是反例，CoTracker3 和 BootsTAPIR 看起來相當好，VGGT 還有可見點被判 hidden。彩色物體與白背景的對比可能有幫助，但這三片動作、大小和背景都不同，不能直接歸因顏色。這一頁最重要的是：原地停留並不是只有形變才會發生。',
        source='reference/SIX_VIDEO_INSIGHTS_zh_TW.md', seconds=65)

    add('Human Review: Deformation Reveals Identity-Specific Failures',
        columns=[('Paper towel: reappearance', 'BootsTAPIR tracks the lower corners; several others lock to the table.\nUpper corners remain hidden after return.\nOne prediction attaches to the arm; another recovers only briefly.'),
                 ('Shirt: folds and layers', 'Shoulder / armpit points become hidden or return to old positions.\nCoTracker3 later attaches an armpit query to a different waist fold.\nSurface-side identity needs a definition.'),
                 ('Wiping: plausible wrong return', 'VGGT stays at old coordinates.\nCoTracker3 / BootsTAPIR later show a stationary table point.\nAllTracker briefly hits the rim, not the queried corner.')],
        takeaway='A point on the cloth—or a visible point—is not necessarily the original material point.',
        notes='這是您人工細看最關鍵的三組觀察。纸巾下方兩角，BootsTAPIR 可以跟到，但 VGGT 和 CoTracker3 留在桌面，因此不能把共同失敗直接當成標註錯誤。上方角離開畫面再回來，多個模型還是一直 hidden；VGGT 後來甚至接到手臂上，AllTracker 有短暫找回後又丟掉的情況。黑衣摺疊則讓我們看到層次和身分問題：原面翻到下面時，判 hidden 可能合理；但回到原位置，或把原腋下點接到另一個腰部折點，就不是成功恢复。擦桌最極端，VGGT 原地不動，CoTracker3 和 BootsTAPIR 偶爾在桌面旧位置重新顯示，AllTracker 一度對到包邊，但不是原角。這些案例把問題從追蹤平滑度推進到材料身分：預測在布上、看起來合理，仍然可能接錯。每片四模型的完整原始觀察也保留在後面的備用頁和文稿。',
        source='reference/SIX_VIDEO_INSIGHTS_zh_TW.md', seconds=80)

    add('The Small Problem Inside Deformable Object Tracking',
        columns=[('Preserve identity', 'Keep the original material-point query when its location becomes uncertain.\nDo not overwrite identity with an unreliable observation.'),
                 ('Recover location', 'After occlusion, exit, flip or self-contact: search again.\nAllow more than one plausible location.'),
                 ('Verify reattachment', 'Distinguish the original point from another corner, fold, layer or background patch.\nAbstain when evidence is insufficient.')],
        takeaway='Location may be uncertain; material identity should persist, and reattachment must be verified.',
        notes='我們現在把大問題縮成三個可分開驗證的部分。第一是 identity persistence：位置暫時不確定時，還要知道原本要找哪一個材料點，不要拿遮擋或錯誤匹配去改壞 query 身分。第二是 location recovery：點再出現之後，要能搜尋候選，必要時保留多個位置，而不是沿著最後一個座標硬接。第三是 verified reattachment：重新找到候選，不代表已經找回原點，要分辨另一個角、另一層、手臂或背景。現有真值能做的事情也不同：稀疏 RGB 標註可以指出一些明確錯點，卻無法認證所有不可見時刻的材料身分；合成 material vertex 可以保留材料索引，但我們的雙面薄殼定義也不等於正反面表面身分。我們會把這些邊界寫進評估，而不是只用二維距離宣稱物理身分已解決。',
        source='reference/PROBLEM_STATEMENT_zh_TW.md', seconds=50)

    add('Denser Labels: Judge Recovery After the Cloth Moves Again', kind='table',
        headers=['Wiping interval', 'Visible GT samples', 'All 8 baselines: PCK4'],
        rows=[['Frames 138–198', '37', '0 / 37'], ['Frames 282–306', '25', '0 / 25']], widths=[4.8,3.3,4.1],
        details='Follow-up labels preserve the original point. Hidden coordinates are still position-scored.\nSome models predict visible in the late interval, but their positions remain wrong.',
        takeaway='Visibility recovery alone does not repair the correspondence.',
        notes='您提醒我們要把後續移動考慮進去，這直接改變了實驗設計。原本重新標幾幀的短區間可能幾乎不動，固定座標也能拿很高分，所以我們延長觀察並補密集標註。擦桌的兩個已確認區間，前段有三十七個可見位置樣本，後段有二十五個，八個 baseline 的 PCK4 都是零。這個結果比 overlay 上看不到點更有資訊：我們把 hidden 的座標也拿來評估，不讓 visibility 頭替錯誤位置遮掩。後段部分模型甚至把點判 visible，但仍在錯位置，因此單純調低可見性的閾值不足以恢復追蹤。這裡是人眼確認過的密集區間；其他不可判身分的時刻仍然保持 unknown，不插值真值，也不從稀疏標註推精確恢復延遲。',
        source='docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md', seconds=55)

    add('Stronger Trackers Help Some Cases, but Not Wiping', kind='table',
        headers=['System', 'Paper towel', 'Shirt', 'Wiping', 'Cube'],
        rows=[['TAPNext++', '32.91', '64.33', '2.04', '81.32'], ['Track-On2 / DINOv2', '34.18', '65.11', '2.04', '94.51'],
              ['Track-On2 / DINOv3', '2.53', '70.87', '2.04', '98.90'], ['Track-On-R', '65.82', '69.16', '2.04', '98.90']],
        widths=[4.3,2,2,2,1.9], details='Sparse PCK4 (%). Per-clip visible denominators: 79 / 642 / 49 / 91.\nAll six clips are development cases; this is not a general model ranking.',
        takeaway='A stronger feature backbone is not a universal recovery mechanism.',
        notes='接著我們換更強的現成模型，看原問題是否只是 baseline 太弱。這张表只放四個代表案例，完整六片數字在備用表。所有數字都是同一份原始稀疏真值的 PCK4，不能和前頁密集區間的分母混用。Track-On-R 在紙巾明顯比較好，魔術方塊也很好；但四個新系統在擦桌都只有百分之二點零四，密集窗口更都是零。DINOv3 的 Track-On2 在紙巾甚至比較差，這說明預訓練特徵更強並不保證找回材料點。我們比較的是完整已訓練系統，Track-On-R 與 Track-On2 還有訓練方法差異，因此不能把所有效果說成 encoder 因果。這六片也都已用於診斷，沒有獨立測試排名的意義。',
        source='reference/RESEARCH_RESULTS_zh_TW.md', seconds=55)

    add('Oracle Re-query: The Late Point Is Trackable Once Located', kind='table',
        headers=['Matched evaluation: frames 283–306', 'AllTracker', 'CoTracker3'],
        rows=[['Original query / continued tracking', '0 / 24', '0 / 24'], ['GT frame-282 query + fresh state', '24 / 24', '24 / 24'], ['Stationary hold at the restart position', '0 / 24', '0 / 24']],
        widths=[7.6,2.3,2.3], details='Correct + visible at <4 normalized pixels. Anchor frame 282 is excluded.\nGT moves ~285 working pixels; inference continues to 392, but verified GT ends at 306.',
        takeaway='A privileged diagnostic, not automatic recovery and not a pure memory ablation.',
        notes='這個 oracle 是我們目前最有用的診斷之一，但需要很小心解讀。在 frame 二百八十二，用人工確認的同一材料點位置重新 query，並從 fresh state 開始，AllTracker 與 CoTracker3 在後面的二百八十三到三百零六，共二十四個可見樣本，都正確且 visible。原始 query 的持续追蹤是零，固定在重啟位置也是零；這段真值移動約二百八十五個工作解析度像素，所以不是只在幾乎靜止的短片段得到成功。關鍵限制是：我們同時改了 anchor 位置、當下 appearance 和模型 state，還用了未來的 GT，因此它不是可部署的自動方法，更不是純 memory 因果證據。模型推論雖然繼續到片尾三百九十二，但我們不能宣稱三百零六之後仍追得準，因為沒有已確認真值。這個結果支持的是在這個局部時刻，定位正確之後可以持續追；接下來要拆開哪一個因素讓原始路徑恢復不了。',
        source='docs/experiments/2026-10-12-identity-pilot/LATE_REQUERY_RESULTS_zh_TW.md', seconds=80)

    add('Hypotheses So Far: What Has Been Tested?', kind='table',
        headers=['Hypothesis', 'Verification', 'Current interpretation'],
        rows=[['Only an initialization / timeline bug?', 'GT queries + coordinate audit', 'Gross mismatch not found on public GT'],
              ['Only the visibility threshold?', 'Score hidden coordinates too', 'Wrong positions persist'],
              ['No point can be tracked after a flip?', 'Late GT re-query + moving hold control', 'Too broad: 24/24 succeeds locally'],
              ['Repeating updates fixes tracking?', 'Same-image repeats, paired new assets', 'No clear average effect']],
        widths=[4.1,4.1,4], details='These controls narrow explanations; they do not isolate one universal failure mechanism.',
        takeaway='Separate initialization, visibility, candidate generation, and candidate acceptance.',
        notes='到這裡我們可以把假設整理成可反駁的問題。首先是不是初始化或時間映射錯誤？公開真值的初始 query 與 source frame audit 沒找到粗大的座標或時間偏差；但這不等於所有原六片人工落點和 feature 初始化都已被認證。第二是不是 visibility 閾值而已？把 hidden 座標也評分後仍然很差，說明至少有定位問題。第三是不是翻面後任何模型都不可能追？局部 GT 重新 query 後能追到後續移動，因此這個說法太強。第四是更新次數是否不夠？剛完成的重複同一張影格控制沒有明確平均改善，後面會給配對結果。這些控制讓我們知道下一輪應該拆開 candidate 生成與 candidate 接受，而不是一次把 encoder、memory、visibility 和 reset 全換掉，再給一個總分。',
        source='reference/RESEARCH_RESULTS_zh_TW.md', seconds=50)

    add('Scale with Public GT, While Keeping the Task Honest', kind='table',
        headers=['Source', 'Dev / held out', 'GT capability and limitation'],
        rows=[['DOT mesh sequences', '10 / 20', 'Fixed vertices; geometric visibility proxy'],
              ['RoboTAP trials', '3 / 29', 'Released 2D / occlusion; mixed object + fixture points'],
              ['VR material-ray-v2 renders', '2 / 8', 'Two-sided thin-shell material IDs; no robot hands']],
        widths=[3.4,2.3,6.5], details='Same GT / queries within each source. PCK4 is strict error <4 on per-axis 256 normalization.\nReport source-macro scores, motion strata, visibility, and source-level uncertainty separately.',
        takeaway='72 sources; 57 held out. These are custom subsets, not full official leaderboards.',
        notes='為了知道六片的現象能否擴大，我們跑了三種公開來源，共七十二個 source，其中十五個 development、五十七個 held out。DOT 的重建 mesh 讓我們追固定 vertex，但 visibility 是幾何代理，也未認證 garment 的獨立性。RoboTAP 有 released 二維位置與遮擋標籤，但 query 混有物件與 fixture，不能稱純布料 benchmark。VR 則用材料 vertex 和 continuous ray 的可見性重建，排除不明的接觸情況；這是雙面薄殼材料索引，不是任意正反面表面身分，也没有機械手。所有系統在同來源使用相同 query 和真值，分數先以來源平均，bootstrap 以來源作單位，不能把幾千個相鄰影格當幾千次獨立實驗。接下來影片是按真值分數挑的 best case，適合看行為，但不能當代表性平均表現。',
        source='docs/presentations/progress_20261013/ASSETS_AND_EVIDENCE.md', seconds=40)

    add('DOT: Near-Perfect Scores Can Hide an Easy Regime', kind='movie', dataset='DOT',
        stats=['AllTracker / C23', 'Dataset macro PCK4: 100.00%', 'Demo: 4296 / 4296', 'Stationary control: 98.83%', 'Moving-source n = 1'],
        takeaway='Best-case demo; DOT here has little diagnostic power for difficult motion or re-detection.',
        notes='DOT 這裡示範的是 AllTracker 的 C23，在已跑的 held-out 来源上它的 macro PCK4 是百分之百，這部 best-case 也是四千二百九十六個樣本全部正確。但我們不把這當作難問題已解決，因為把點完全固定在初始位置的對照就有百分之九十八點八三。而符合大位移條件的來源只有一個，無法估計可信的 moving uncertainty。這就是為什麼平均追蹤分數可能很漂亮，卻不足以回答遮擋或形變之後是否追回同一點。影片播放十五 FPS 只是 review 速度，不是來源時間介入；我們的評分沿用原 source frame IDs。',
        source='docs/presentations/progress_20261013/overlay_manifest.json', seconds=40)

    add('RoboTAP: Good Candidates Exist, but Selection Still Matters', kind='movie', dataset='RoboTAP',
        stats=['Custom4 verifier / rgb2', 'OFFLINE, four-teacher pool', 'Dataset PCK4: 95.16%', 'Moving PCK4: 88.84%', 'Demo: 1979 / 1979'],
        takeaway='Best-case demo; paired verifier − AllTracker: +1.12 pp, 95% CI [−0.09, 2.72].',
        notes='RoboTAP 的示範是 rgb2 的 Custom4 verifier，這部位置分數是一千九百七十九個全部正確，但資料集 macro 是百分之九十五點一六，moving 子集是八十八點八四。一定要標示這是 offline verifier，使用完整序列和四個已快取教師輸出，不能和單一 causal tracker 談相同部署成本。四個教師是 AllTracker、CoTracker3 online、TAPNext++ 和 DINOv2 Track-On2，没有新增的 DINOv3 或 Track-On-R。它相對 AllTracker 的來源配對提升約一點一二個百分點，信賴區間跨零，所以不宣稱整體可靠勝出。不過 moving 候選聯集相當高，這個環境的候選常已存在，選擇與可見性仍有可研究空間。也別把混合 robot 物件與 fixture 的成果直接當真實布料結論。',
        source='docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md', seconds=50)

    add('VR Folding: Overall Accuracy Hides Large-Motion Failure', kind='movie', dataset='VR',
        stats=['Custom4 / 06016 Trousers', 'OFFLINE, four-teacher pool', 'Dataset PCK4: 69.18%', 'Moving PCK4: 3.72%', 'Demo: 144 / 193', 'Demo moving: 0 / 45'],
        takeaway='Even the best selected demo fails on its moving points; two-sided material GT is not surface-side GT.',
        notes='VR 這頁最值得注意的是整體與 moving 分數的反差。Custom4 verifier 的整體 macro PCK4 是六十九點一八，但大位移只有三點七二。按最高 PCK4 挑出的這部 Trousers 最佳示範，整體一百四十四除以一百九十三，但它的大位移樣本是零除以四十五。這不是挑一個最差的片段來證明失敗，而是連最佳整體示範也不能反映大位移能力。原四個候選的 moving 聯集也不高，所以在這個 uniform cloth、無手、固定相機的合成條件下，不能只靠 verifier 或 visibility 調整期待全面恢復。另一方面，我們使用的是雙面薄殼材料位置真值，不能把它說成解決真實 self-contact 後的表面層身分。這些結果先定位搜尋與外觀線索的限制，再用真實資料驗證外部有效性。',
        source='docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md', seconds=55)

    add('Candidate Availability and Verification Are Different Bottlenecks', kind='table',
        headers=['Moving source-macro PCK4 (%)', 'RoboTAP (n=20)', 'VR (n=8)'],
        rows=[['AllTracker', '86.22', '1.71'], ['Custom4 verifier (offline)', '88.84', '3.72'], ['GT union of the same four candidates', '95.14', '10.88']],
        widths=[7.2,2.5,2.5], details='GT union is privileged, per-frame, and need not form a coherent trajectory.\nThe four-candidate pool excludes DINOv3 Track-On2 and Track-On-R.',
        takeaway='First ask whether a correct candidate exists; only then quantify same-pool selection failures.',
        notes='我們用候選聯集把兩個問題分開。如果知道真值，每幀在四個候選中挑任何正確的位置，RoboTAP 的 moving score 可以到九十五點一四，而實際 verifier 是八十八點八四，因此同池選擇還有差距。VR 則只有十點八八的聯集，這表示現有四候選大多根本沒有正確位置，不能全怪 verifier。但是這個聯集不是一條可部署、連續的軌跡，只是事後知道真值的上限診斷，也還沒有包含新跑完的 DINOv3 和 Track-On-R。所以接下來第一優先是用同一批已保存的六個輸出重算候選覆蓋，避免拿舊四模型上限當最新六模型上限。只有在同一候選池内確定有正確答案，我們才能更乾淨地研究候選身分驗證。',
        source='docs/experiments/2026-10-13-public-gt/VERIFIER_RESULTS.md', seconds=50)

    add('Just Completed: Material Texture × Repeated Updates', kind='table',
        headers=['Hypothesis / primary contrast', 'Effect (pp)', 'Adjusted 97.5% CI'],
        rows=[['Texture adds useful identity / matching cues', '+10.97', '[+5.15, +17.14]'], ['More identical-image updates improve recovery', '−0.94', '[−5.45, +3.04]']],
        widths=[7.1,2,3.1], details='12 fresh assets × uniform / texture × 1 / 3 identical-image updates × 2 causal trackers = 96 runs.\nPrimary: moving PCK4 of the two-candidate GT union; asset-motion paired bootstrap.',
        takeaway='Controlled texture improves candidate coverage; repeats alone show no clear mean benefit.',
        notes='這個批次在製作投影片時剛完成，所以把之前正在跑的實驗更新成已完成結果。它使用十二個新的 asset，六件 T-shirt、六件 trousers，每個做 uniform 和人工程序紋理，再交叉一張影格更新一次或同張更新三次，兩個 causal tracker，共九十六次推論。材料 ID、初始 query、真值、camera、motion 和光線都保持相同。事先指定的主要指標是大位移位置的兩候選真值聯集，配對 bootstrap 以 asset-motion 為單位，兩個 primary contrast 用百分之九十七點五的 family-adjusted 區間。紋理效果增加十點九七個百分點，區間完全正向；重複更新是負零點九四，區間跨零。這支持人工材質線索能提高這個候選池的覆盖，但不證明真实布料身分已解決。重複影格也没有增加新的物理觀察，而且會同時改變 compute 和 memory 的時間跨度，所以不能簡化成純 FPS 實驗。',
        source='docs/experiments/2026-10-13-material-cues/RESULTS.md', seconds=70)

    add('Next Experiments I: Locate the Bottleneck Before a New Method', kind='table',
        headers=['Hypothesis', 'Matched verification', 'Decision / status'],
        rows=[['Correct candidates exist in the expanded pool', 'CPU: four vs six tracker unions; same IDs / GT', 'Proposed; use cached predictions first'],
              ['Coarse features find the point, refinement loses it', 'DINO patch recall vs refined recall @1/5/20', 'Proposed; choose search or refinement'],
              ['Observation density causes failures', 'Stride 1/2/4; score shared source timestamps', 'Proposed; separate memory span controls']],
        widths=[4,4.7,3.5], details='Status at deck preparation: benchmark, verifier and cue96 completed; the following tests are proposed.\nFreeze development settings; use new sources for confirmatory claims.',
        takeaway='Correct candidates absent → improve generation. Present but rejected / mischosen → investigate verification.',
        notes='現在 public matching、verifier 和 fresh cue 九十六都已完成，持續的是 CPU 文件更新，没有把新 GPU 實驗說成已啟動。接下來第一個假設是：加上 DINOv3 與 Track-On-R 之後，正確候選其實已經存在。驗證只需要讀已保存的六個輸出，在同一個 point、同一個時間、同一個真值上重算 four versus six union，並分出候選全錯、同池選錯，以及位置對但判 hidden。若正確候選仍少，第二個實驗拆 coarse patch recall 與 refinement，固定 matcher 與解析度計畫，避免把 patch 量化誤差誤認特徵失敗。第三個實驗才是真正不同觀察間隔，用 stride 一、二、四，在共同原始時間点评分，並另設 memory 時間跨度對照。它和剛才重複同張影格互補，不能互相替代。這三個是下一輪提案，會先用 development 凍結設定，再指定新來源作確認。',
        source='reference/NEXT_EXPERIMENT_OPTIONS_zh_TW.md', seconds=50)

    add('Next Experiments II: Test State, Identity Evidence, and Transfer', kind='table',
        headers=['Hypothesis', 'Controls and falsification', 'Acceptance criterion'],
        rows=[['State / template contamination prevents return', 'Same oracle location: state × template controls', 'Track 5/15/30 frames after anchor'],
              ['Material neighbors verify ambiguous candidates', 'Fixed pool: no / image / material neighbors', 'Fewer wrong identities at matched coverage'],
              ['Synthetic cue gains transfer to real cloth', 'Blind point roles; new cloth scenes + adjudicated GT', 'Same-point recovery after later motion']],
        widths=[4,4.7,3.5], details='All proposed. GT locations / topology are labeled privileged controls.\nIf a control cannot isolate state from appearance, report the coupling; do not claim memory causality.',
        takeaway='Measure wrong reattachment, recovery survival, accepted coverage, and cost—not smoothness alone.',
        notes='再來是更接近機制與新方法的三個假設。第一，原 state 或 template 是否污染身分？在同一個 oracle anchor 位置，比較持续 state、只改位置、fresh state，以及初始或當前 template，query 數與後續窗口都一致。若 adapter 没办法獨立干預，就如實說耦合，不把位置與外觀一起改的 reset 稱純 memory 結果。第二，材料鄰接能否驗證候選？保持候選池固定，比無鄰接、影像鄰居、RGB 估計材料鄰居，以及明確標 privileged 的真值 topology。主要看相同 coverage 下錯身分接回是否减少，不能只看點在布上。第三，人工紋理的提升是否能轉到真實布料？先盲於 prediction 分類 RoboTAP point 是 cloth、object、fixture 還是 unknown，再另收新來源與第二位標註者覆核；必要時就承認公開資料不足。真實來源必須看到再現後继续移動，而不是只在短靜止區間成功。這些結果才會決定我們要訓練什麼表示。',
        source='reference/NEXT_EXPERIMENT_OPTIONS_zh_TW.md', seconds=55)

    add('Related Work Already Addresses Parts of This Problem',
        columns=[('Identity persistence', 'TAPTRv3: initial feature anchor; visibility-weighted history.\nGarmentTracking: canonical / NOCS evidence.\nOmniMotion: shared canonical space.'),
                 ('Uncertain locations', 'GenPT: multiple trajectories with flow matching.\nConfidence selection trails GT-oracle selection.\nAdding a generative tracker is not itself novel.'),
                 ('Verified re-detection', 'MFTIQ: independent matching quality.\nReTracker: global matching + memory.\nTAPNext++: re-detection evaluation.\nTrack-On: memory / learned verification.')],
        takeaway='Possible gap: material-specific evidence for safe reattachment under folds, flips, and self-contact.',
        notes='方法提案前先交代前人已經做過什麼。TAPTRv3 保留 initial feature anchor，並用可見性降低不可靠歷史的影響，這和位置不確定但身分不要被覆寫很接近。GarmentTracking 和 OmniMotion 用 canonical 表示維持對應，但前者輸入和初始化需求不同，後者的一致性也不保證物理材料正確。GenPT 已經用 flow matching 建多條可能軌跡，因此我們不能把生成式、多假設追蹤當全新方向；它的 confidence 選擇與知道真值的最佳候選還有差距，正好提醒候選與選擇是兩個問題。MFTIQ 把 matching quality 獨立驗證，ReTracker 用 global matching 和 memory，TAPNext++ 評估再偵測，Track-On 系列已有 memory 與 learned verifier。這些方法提供非常重要的 baseline。比較值得驗證的差距是，外觀相似且時間合理的布料候選，是否需要額外材料鄰接或層次證據，才能安全接回原點；目前這是研究問題，不是已證明的新穎性。',
        source='docs/presentations/progress_20261013/LITERATURE_SOURCES.md', seconds=55)

    add('Potential Approach: Identity-Conditioned Hypotheses + Verification', kind='pipeline',
        stages=[('Persistent identity', 'Original query + protected history\nMaterial-neighborhood representation'),
                ('Location hypotheses', 'Conditional flow matching / diffusion\nMultiple possible correspondences'),
                ('Accept or retain', 'Material evidence + calibrated verification\nReject unsupported reattachment')],
        details='A proposal, not an implemented method. Flow matching here is generative modeling, not optical flow.\nCompare Gaussian / mixture / heatmap uncertainty and fixed-pool verification controls.',
        takeaway='Success: fewer confident wrong reattachments, with useful coverage and sustained recovery.',
        notes='最後的方法想法是讓身分表示與當下位置分開。第一層保留原 query 和受保護的可靠歷史，嘗試讓表示學到材料鄰接，而不只是影像中近的點。第二層用條件 flow matching 或 diffusion 表達多個可能 correspondence；這裡的 flow 是生成式分布模型，不是 optical flow。第三層用材料證據和校準後的 verifier 決定接受候選，證據不夠時保留原身分與多個位置，不急著硬接。要強調，這個系統尚未實作，GenPT 已經做生成式軌跡，memory 和 re-ranking 也有很多前人；真正要證明的增益是材料條件與安全接受機制。實驗會比較 Gaussian、mixture 或 heatmap 的不確定性表示，以及固定候選池的驗證對照。驗收包含錯誤但高信心的接回、可見後恢復與持续追蹤、coverage-risk 和成本；若 GT 支持再量 UV 或沿布面距離。不能靠把所有點都拒絕來取得低錯誤率。下一步先完成候選與機制分解，再決定是否投入表示學習。',
        source='reference/NEXT_EXPERIMENT_OPTIONS_zh_TW.md', seconds=65)

    # Full, faithful human observations remain accessible, not compressed away.
    original = (ROOT / 'reference/SIX_VIDEO_INSIGHTS_zh_TW.md').read_text()
    chapters = re.findall(r'(?ms)^## ([RD]\d[^\n]*)\n(.*?)(?=^## |\Z)', original)
    appendix = [
        ('Yellow Block', [('VGGT + TAPIP3D', 'Stable at rest; visible points become hidden after lift; two drift inward; no later recovery.'), ('CoTracker3 online', 'Two points drift to the table and stay there; another drifts, becomes hidden, and is lost.'), ('BootsTAPIR', 'Similar behavior; three points are left on the table.'), ('AllTracker', 'Human reviewer reports behavior similar to CoTracker3; no separate point counts supplied.')]),
        ('Patterned Tray', [('VGGT + TAPIP3D', 'Partial occlusion tracking, then loss; one visible point freezes / hides, another tracks well.'), ('CoTracker3 online', 'Occluded point switches; exit-bound point locks to the table; one visible point freezes.'), ('BootsTAPIR', 'Tracks the exit-bound point until exit; prolonged occlusion loses a point; one visible point freezes.'), ('AllTracker', 'Prolonged occlusion loses a point; premature hiding on exit; one visible point freezes.')]),
        ('Rubik’s Cube', [('VGGT + TAPIP3D', 'Premature hiding before occlusion; all hidden during lift; center returns; lower point remains stale.'), ('CoTracker3 online', 'Human reviewer: largely accurate, with some upper-right localization error.'), ('BootsTAPIR', 'Human reviewer: very good; the original “95%” was subjective, not a computed metric.'), ('AllTracker', 'Center / other points mostly good; upper-right falsely hidden for the remainder.')]),
        ('ALOHA Paper Towel', [('VGGT + TAPIP3D', 'Lower points lock to table; an upper point stays hidden after return and later attaches to the arm.'), ('CoTracker3 online', 'Lower points lock to table; upper points remain hidden after lowering.'), ('BootsTAPIR', 'Lower corners succeed; upper corners show premature hiding and occlusion loss.'), ('AllTracker', 'Lower-left succeeds; other points hide / drift; upper-right briefly returns and is lost again.')]),
        ('Shirt Folding', [('VGGT + TAPIP3D', 'Initial movement followed; folding leaves shoulder / armpit predictions at old positions; strong fold fails.'), ('CoTracker3 online', 'Most fold points hide; later an armpit query reappears at a different waist fold.'), ('BootsTAPIR', 'All six queries become hidden after side folding and remain so.'), ('AllTracker', 'Similar to CoTracker3, but without the final wrong-point return.')]),
        ('Table Wiping', [('VGGT + TAPIP3D', 'Flipping starts a permanent old-position lock.'), ('CoTracker3 online', 'Hidden after flip; one later returns at the old table position and stays there.'), ('BootsTAPIR', 'Same qualitative pattern as CoTracker3: hidden / wrong table reappearance.'), ('AllTracker', 'Almost always hidden; one transient rim prediction is not the queried corner.')])]
    assert len(chapters) == len(appendix) == 6
    for (name, rows), (heading, full) in zip(appendix, chapters):
        add('Human Review Backup: ' + name, kind='table', headers=['Tracker', 'Preserved human observation'],
            rows=rows, widths=[3.35,8.85],
            details='Qualitative review by the original annotator. Semantic point descriptions are not all mapped to point IDs.',
            takeaway='Initialization, color effects, and surface-side identity remain hypotheses / definitions, not measured causes.',
            notes='這一頁保存原始人工 review，供討論時逐點對照。\n\n## ' + heading + '\n' + full,
            source='reference/SIX_VIDEO_INSIGHTS_zh_TW.md', seconds=0, backup=True)
    add('Backup: Full Six-Clip Stronger-Baseline Results', kind='table',
        headers=['System', 'Paper', 'Shirt', 'Wipe', 'Block', 'Tray', 'Cube'],
        rows=[['TAPNext++','32.91','64.33','2.04','91.74','55.73','81.32'],
              ['Track-On2 / v2','34.18','65.11','2.04','58.72','48.85','94.51'],
              ['Track-On2 / v3','2.53','70.87','2.04','67.89','51.91','98.90'],
              ['Track-On-R','65.82','69.16','2.04','77.98','66.41','98.90']],
        widths=[3.2,1.5,1.5,1.5,1.5,1.5,1.5],
        details='Sparse PCK4 (%); denominators: 79 / 642 / 49 / 109 / 131 / 91.\nDo not pool these development clips as independent evidence for a universal ranking.',
        takeaway='Original human observations and computed scores answer different questions.',
        notes='這是六片新 baseline 的完整數字表，全部是原始稀疏真值的 PCK4。每片分母不同且都是 development case，所以不把它們直接池化或宣稱模型排名。原始四個模型的完整人工觀察保留在前六張備用頁，正式歷史指標仍在原六片結果文件；不混用 delta average、主觀評分與 PCK4。',
        source='reference/RESEARCH_RESULTS_zh_TW.md', seconds=0, backup=True)


def txt(text, x, y, w, height, size=21, color=INK, bold=False):
    # Fit based on the same font/layout model as the preview, without truncation.
    for pt in range(size, min(size,14)-1, -1):
        font = h.ImageFont.truetype(h.BOLD if bold else h.FONT, round(pt * h.S / 72))
        count = 0
        for paragraph in str(text).split('\n'):
            line = ''
            for word in paragraph.split():
                candidate = (line + ' ' + word).strip()
                if h.draw.textlength(candidate, font=font) > w*h.S and line:
                    count += 1
                    line = word
                else:
                    line = candidate
            count += 1
        if count * pt / 72 * 1.18 <= height + .01:
            return h.txt(text, x,y,w,height,size=pt,color=color,bold=bold)
    raise ValueError(('Text cannot fit', len(h.slides), text))


def update_quantitative_content(q):
    """Use the same verified unrounded values for slides and manuscript tables."""
    pct=lambda x:'N/A' if x is None else f'{100*x:.2f}'
    by={(r['model'],r['clip']):r for r in q['six_sparse']}
    public={(r['dataset'],r['model']):r for r in q['public_summary']}
    main=CONTENT[6]
    main['title']='Eight Trackers: Gains on Paper, Persistent Wiping Failure'
    clips=[c for c,_ in CLIPS if c not in ['rigid_yellow_block','rigid_patterned_tray']]
    main['rows']=[[LABELS[m]]+[pct(by[m,c]['pck4']) for c in clips] for m in ORDER]
    main['compact']=True
    main['details']='Sparse PCK4 (%); visible n = 79 / 642 / 49 / 91. All six clips are development.'
    main['notes']+='\n\n量化補充：原四模型與新四模型現在同表。紙巾BootsTAPIR '+pct(by['bootstapir',CLIPS[0][0]]['pck4'])+'%，Track-On-R '+pct(by['trackonr',CLIPS[0][0]]['pck4'])+'%；擦桌最好的原baseline也僅2/49=4.08%。這是同片可見樣本micro，不能作跨場景顯著性推論。'
    full=CONTENT[25]
    full['title']='Full Six-Clip Results: All Eight Trackers'
    full['rows']=[[LABELS[m]]+[pct(by[m,c]['pck4']) for c,_ in CLIPS] for m in ORDER]
    full['compact']=True
    full['details']='Sparse PCK4 (%); visible n = 79 / 642 / 49 / 109 / 131 / 91. Development only.'
    full['notes']+='\n\n'+md_table(['Model']+[label for _,label in CLIPS],full['rows'])
    full['source']='docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md'
    def ci(stat):
        if stat is None:return 'N/A'
        if stat.get('ci95') is None:return pct(stat['mean'])+'; CI N/A'
        return f'{100*stat["mean"]:.2f} [{100*stat["ci95"][0]:.2f}, {100*stat["ci95"][1]:.2f}]'
    def notes_table(dataset):
        rows=[]
        for m in PUBLIC_ORDER:
            r=public[dataset,m]
            rows.append([LABELS[m]]+[ci(r[k])+('；n='+str(r[k]['groups']) if r.get(k) is not None else '') for k in ['pck4','correct_visible4','large_displacement_pck4','AJ_RD']])
        return md_table(['Model','PCK4 [95% CI]','Correct+visible4 [95% CI]','Moving [95% CI]','AJ_RD [95% CI]'],rows)
    for index,dataset,model in [(10,'DOT','alltracker'),(11,'RoboTAP','verifier_custom4'),(12,'VR-Folding-rendered-material-ray-v2','verifier_custom4')]:
        s=CONTENT[index];r=public[dataset,model]
        if dataset=='DOT':
            s['stats']=['AllTracker / C23','PCK4 '+ci(r['pck4'])+'; n=20','Demo: 4296 / 4296',
                        'Stationary control: '+pct(q['stationary'][dataset]['mean'])+'%','Moving-source n = 1']
        elif dataset=='RoboTAP':
            s['stats']=['Custom4 (offline) / rgb2','PCK4 '+ci(r['pck4']),
                        'Correct+visible '+pct(r['correct_visible4']['mean'])+'; n=29',
                        'Moving '+ci(r['large_displacement_pck4']),
                        'AJ_RD '+pct(r['AJ_RD']['mean'])+'; n=23','Demo: 1979 / 1979; moving n=20']
        else:
            s['stats']=['Custom4 (offline) / 06016','PCK4 '+ci(r['pck4'])+'; n=8',
                        'Correct+visible '+pct(r['correct_visible4']['mean']),
                        'Moving '+ci(r['large_displacement_pck4']),
                        'Demo: 144 / 193','Demo moving: 0 / 45']
        s['notes']+='\n\n### 最新完整量化表（備查）\n\n'+notes_table(dataset)+'\n\n所有CI為source bootstrap的描述區間；PCK與correct+visible使用同一位置分母，moving與AJ_RD的source數另列。'
    # All full tables live in backup; the 19-page, 20-minute main story is stable.
    for dataset,label in DATASETS.items():
        rows=[]
        for m in PUBLIC_ORDER:
            r=public[dataset,m]
            rows.append([LABELS[m]]+[pct(r[k]['mean']) if r.get(k) is not None else 'N/A' for k in ['pck4','correct_visible4','large_displacement_pck4','AJ_RD']])
        n=public[dataset,'alltracker']['pck4']['groups'];moving=public[dataset,'alltracker']['large_displacement_pck4']['groups']
        aj=public[dataset,'alltracker'].get('AJ_RD');aj_n=0 if aj is None else aj['groups']
        add('Quantitative Backup: '+label,kind='table',headers=['System','PCK4','Correct+vis','Moving','AJ_RD'],
            rows=rows,widths=[4.3,2,2,2,1.9],compact=True,
            details=f'Values (%): overall n={n}; moving n={moving}; AJ_RD n={aj_n if aj_n else "N/A"}. Full 95% CIs in notes.',
            takeaway='Source-macro, custom held-out subsets. Custom4 is offline; missing / hidden positions remain scored.',
            notes=notes_table(dataset)+'\n\n不同metric的source數不同，N/A不能填0。這不是完整官方leaderboard；原始six-video micro不可與source macro混池。',
            source='docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md',seconds=0,backup=True)
    lookup={(r['condition'],r['model']):r for r in q['cue_conditions']}
    union='GT union of two candidates'
    CONTENT[14]['details']='12 fresh assets × 4 matched conditions × 2 causal trackers = 96 runs.\nMoving GT union: uniform '+pct(lookup['uniform',union]['moving_pck4'])+'% → texture '+pct(lookup['texture',union]['moving_pck4'])+'%; paired effect +10.97 pp.'
    CONTENT[14]['notes']+='\n\n四條件量化補充：两候選聯集uniform1 13.50%、texture1 24.47%、uniform3 12.56%、texture3 13.65%。TAPNext++在uniform重複時5.60→0.74%，R則9.53→12.10%；這是個別模型次要描述，primary union差值與family-adjusted CI仍以封存contrast為準，不能從這張表隔離memory機制。'
    cue_rows=[[c]+[pct(lookup[c,m]['moving_pck4']) for m in ['tapnextpp','trackonr','GT union of two candidates']] for c in ['uniform','texture','uniform_hold3','texture_hold3']]
    add('Quantitative Backup: Four Material-Cue Conditions',kind='table',
        headers=['Condition','TAPNext++','Track-On-R','GT union (2)'],rows=cue_rows,widths=[4,2.7,2.7,2.8],
        details='Moving PCK4 (%); 12 fresh assets / condition. Last-copy predictions scored on original timestamps.\nCondition means are secondary descriptions; paired primary contrasts retain adjusted 97.5% CIs.',
        takeaway='Texture changes synthetic appearance cues; repeats add updates, not physical observations.',
        notes=md_table(['Condition','TAPNext++ moving PCK4','Track-On-R moving PCK4','Two-candidate union'],cue_rows)+'\n\n12個新asset source-macro，不能按repeat複製數擴充分母。Primary兩contrast才使用family-adjusted97.5%區間；單條件平均是描述性補充。',
        source='docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md',seconds=0,backup=True)
    effects=[]
    for r in q['paired_effects']:
        if r['dataset']=='DOT':continue
        e=r['effect'];c=e['ci95']
        effects.append([DATASETS[r['dataset']].replace(' material-ray-v2',''),r['comparison'].replace('trackon2_dinov3','DINOv3-2').replace('trackon2','DINOv2-2').replace('trackonr','Track-On-R'),f'{100*e["mean"]:+.2f} [{100*c[0]:+.2f}, {100*c[1]:+.2f}]'])
    for r in q['verifier_effects']:
        if r['baseline']=='alltracker' and r['dataset']!='DOT':
            e=r['verifier_minus_baseline_pck4'];c=e['ci95']
            effects.append([DATASETS[r['dataset']].replace(' material-ray-v2',''),'Custom4 − AllTracker',f'{100*e["mean"]:+.2f} [{100*c[0]:+.2f}, {100*c[1]:+.2f}]'])
    add('Quantitative Backup: Paired Effects and Uncertainty',kind='table',
        headers=['Dataset','Paired comparison','PCK4 difference [95% CI]'],rows=effects,widths=[2.4,5.7,4.1],
        details='Differences in percentage points; source-paired descriptive bootstrap: RoboTAP n=29, VR n=8.\nReleased systems differ in task-trained checkpoints; these are not encoder-only causal estimates.',
        takeaway='A CI crossing zero does not establish a consistent average improvement.',
        notes=md_table(['Dataset','Comparison','Difference pp [95% CI]'],effects)+'\n\n探索性配對比較，不將全部contrast當確認性familywise結果，不隔離encoder、memory或特定訓練因素。',
        source='docs/presentations/progress_20261013/QUANTITATIVE_RESULTS_zh_TW.md',seconds=0,backup=True)


def start(s, index):
    h.slide = h.prs.slides.add_slide(h.prs.slide_layouts[6])
    h.canvas = Image.new('RGB', (1600,900), 'white')
    h.draw = ImageDraw.Draw(h.canvas)
    h.slides.append(h.canvas)
    h.all_text.append([])
    h.slide.background.fill.solid()
    h.slide.background.fill.fore_color.rgb = h.RGBColor.from_string(WHITE)
    txt('DEFORMABLE OBJECT TRACKING  /  '+('BACKUP' if s.get('backup') else 'RESEARCH PROGRESS'), .5,.24,12,.3,11,TEAL,True)
    txt(s['title'], .5,.8,12.3,1.0,33,INK,True)
    h.box(.5,1.88,12.3,.025,TEAL)
    txt('13 OCT 2026  |  Evidence snapshot; custom subsets  |  English slides / Chinese notes',.5,7.15,11.4,.22,10,MUTED)
    txt(f'{index:02d}',12.35,7.13,.45,.28,12,MUTED)
    txt(s['takeaway'],.55,6.48,12.15,.58,20,TEAL,True)
    h.note(s['notes']+'\n\nEvidence: '+s['source']+'\nSuggested time: '+str(s['seconds'])+' seconds.')


def table(s):
    widths = s['widths']
    compact=s.get('compact',False)
    y = 2.17
    header_h = .55 if compact else .62
    n = len(s['rows'])
    row_h = .4 if compact else min(.85, 2.8/n)
    x = .55
    for v,w in zip(s['headers'],widths):
        h.box(x,y,w,header_h,INK)
        txt(v,x+.12,y+.10,w-.24,header_h-.16,19,WHITE,True)
        x += w
    for i,row in enumerate(s['rows']):
        x=.55
        for j,(v,w) in enumerate(zip(row,widths)):
            yy=y+header_h+i*row_h
            h.box(x,yy,w,row_h, LIGHT if i%2==0 else WHITE)
            txt(v,x+.12,yy+(.06 if compact else .1),w-.24,row_h-(.08 if compact else .15),19 if compact else 20,INK,j==0)
            x+=w
    txt(s.get('details',''),.6,y+header_h+n*row_h+(.13 if compact else .22),12.05,.34 if compact else .62,16 if compact else 18,MUTED)


def columns(s):
    cols=s['columns']
    gap=.23
    w=(12.2-gap*(len(cols)-1))/len(cols)
    for i,(title,body) in enumerate(cols):
        x=.55+i*(w+gap)
        h.box(x,2.2,w,3.9,LIGHT)
        h.box(x,2.2,.05,3.9,TEAL)
        txt(title,x+.2,2.4,w-.4,.82,24,INK,True)
        txt(body,x+.2,3.4,w-.4,2.45,22,INK)


def gallery():
    registry=json.loads((ROOT/'results/tracker_comparison_jobs.json').read_text())['clips']
    names=[('rigid_yellow_block','Yellow block / 4 corners'),('rigid_patterned_tray','Patterned tray / 4 corners'),('rigid_rubiks_cube','Rubik’s cube / 3 points'),
           ('aloha_high_ep000_5to10','Paper towel / 4 corners'),('youtube_cloth','Shirt folding / 6 points'),('youtube_wipe_table','Wiping / 2 corners; query 102')]
    for i,(cid,label) in enumerate(names):
        rgb=np.load(ROOT/registry[cid]['prepared']/'rgb.npy',mmap_mode='r')
        frame=102 if cid=='youtube_wipe_table' else 0
        arr=np.asarray(rgb[frame])
        if arr.ndim==3 and arr.shape[0]==3: arr=arr.transpose(1,2,0)
        if arr.dtype!=np.uint8:
            arr=np.clip(arr*(255 if arr.max()<=1 else 1),0,255).astype(np.uint8)
        path=ASSETS/(cid+'_query.jpg')
        Image.fromarray(arr).save(path,quality=90)
        x=.55+(i%3)*4.15; y=2.07+(i//3)*2.03
        h.picture(path,x,y,3.95,1.65)
        txt(label,x,y+1.69,3.95,.31,16,INK,True)


def extract_video(a, slug, duration=12):
    src=ROOT/a['video_path']
    dest=ASSETS/(slug+'.mp4')
    full=a['video']['duration_seconds']
    start=0
    # Selected source frames remain unchanged; only the playback excerpt changes.
    if not dest.exists():
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),'-hide_banner','-loglevel','error','-y','-ss',str(start),'-i',str(src),'-t',str(min(full,duration)),
                        '-an','-c:v','libx264','-crf','22','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)],check=True)
    poster=ASSETS/(slug+'.jpg')
    with av.open(str(dest)) as c:
        frame=next(c.decode(video=0))
        frame.to_image().save(poster,quality=92)
    return dest,poster,dict(source=str(src.relative_to(ROOT)),source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
                            excerpt_start_seconds=start,excerpt_duration_seconds=min(full,duration),full_duration_seconds=full,
                            scope='excerpt playback; all printed metrics are full-source or dataset scores')


def movie(s, manifest, entries):
    a=next(a for a in manifest['recommended_overlays'] if (s['dataset']=='VR' and a['dataset'] not in ['DOT','RoboTAP']) or a['dataset']==s['dataset'])
    path,poster,provenance=extract_video(a,s['dataset'].lower()+'_best')
    h.box(.55,2.15,8.05,4.08,LIGHT)
    h.movie(path,poster,.55,2.15,8.05,4.08)
    im=Image.open(poster);r=min(8.05/im.width,4.08/im.height)
    iw,ih=im.width*r,im.height*r
    bounds=[.55+(8.05-iw)/2,2.15+(4.08-ih)/2,iw,ih]
    for i,text in enumerate(s['stats']):
        txt(text,8.85,2.2+i*.48,3.9,.43,21,INK,i==0)
    txt('Best-case; full-source scores\nScores (%); 95% source CI\nGT green / prediction magenta\nHollow = model hidden\n15 fps; click to play',8.85,5.03,3.9,1.22,14,MUTED)
    entries.append(dict(slide=len(h.slides),file=str(path.relative_to(OUT)),bounds=bounds,caption=a['caption_en'],**provenance))


def pipeline(s):
    for i,(title,body) in enumerate(s['stages']):
        x=.55+i*4.18
        h.box(x,2.75,3.85,2.0,LIGHT)
        txt(title,x+.18,2.97,3.5,.55,24,INK,True)
        txt(body,x+.18,3.62,3.5,1.0,20,INK)
        if i<2: txt('→',x+3.86,3.4,.3,.6,26,TEAL,True)
    txt(s['details'],.6,5.16,12.0,.95,19,MUTED)
    txt('Proposed evaluation: identity error where GT permits  •  recovery survival  •  coverage–risk  •  runtime',.6,2.13,12.0,.43,17,MUTED)


def main():
    for p in [DOC,OUT,ASSETS,PREV]:p.mkdir(parents=True,exist_ok=True)
    cue_marker=ROOT/'results/material_cue_controls_20261013/completion.json'
    assert json.loads(cue_marker.read_text())['status']=='completed', 'Do not claim uncompleted cue results'
    cue_report=ROOT/'results/material_cue_controls_20261013/fresh_review/report.json'
    if cue_report.exists():
        assert hashlib.sha256(cue_report.read_bytes()).hexdigest()==json.loads(cue_marker.read_text())['report_sha256']
    content()
    quantitative=build_quantitative()
    update_quantitative_content(quantitative)
    # Traditional Chinese speaking copy; leave quoted source chapters intact.
    traditional = str.maketrans('纸张旧断区间复后时单这标现还术义学习图刚实对种线类属从见为进识当与说减',
                               '紙張舊斷區間復後時單這標現還術義學習圖剛實對種線類屬從見為進識當與說減')
    for s in CONTENT:
        if not s.get('backup'):
            s['notes'] = s['notes'].translate(traditional)
    # Background additions are manuscript-only; slide numbering stays stable.
    briefing_path = DOC/'TRACKER_DATASET_BRIEFINGS_zh_TW.md'
    briefing_text = briefing_path.read_text()
    briefings = re.findall(r'(?ms)^## Slide (\d+) — [^\n]+\n(.*?)(?=^## Slide |\Z)',briefing_text)
    assert [int(n) for n,_ in briefings] == [3,7,10,11,12,13]
    for number,body in briefings:
        s=CONTENT[int(number)-1]
        original=s['notes']
        s['notes']=body.strip()+'\n\n### 原有實驗解讀（備查）\n\n'+original
    h.prs=Presentation();h.prs.slide_width=Inches(h.SW);h.prs.slide_height=Inches(h.SH)
    h.prs.core_properties.title='Deformable Object Tracking | Research Progress | 13 Oct 2026'
    h.prs.core_properties.author='Deformable Object Tracking Research'
    h.prs.core_properties.subject='Human review, recovery controls, scaled public GT, hypotheses and proposed approach'
    h.slides=[];h.media=[];h.all_text=[];h.ASSETS=ASSETS
    manifest=json.loads((DOC/'overlay_manifest.json').read_text())
    entries=[]
    for i,s in enumerate(CONTENT,1):
        start(s,i)
        {'columns':lambda:columns(s),'table':lambda:table(s),'gallery':gallery,
         'movie':lambda:movie(s,manifest,entries),'pipeline':lambda:pipeline(s)}[s['kind']]()
    pptx=OUT/'Deformable_Object_Tracking_Progress_EN.pptx'
    h.prs.save(pptx)
    for i,im in enumerate(h.slides,1):im.save(PREV/f'slide_{i:02d}.jpg',quality=92)
    h.slides[0].save(OUT/'Progress_Static_Preview.pdf',save_all=True,append_images=h.slides[1:],resolution=h.S)
    contact=Image.new('RGB',(1600,((len(h.slides)+3)//4)*248),'white')
    d=ImageDraw.Draw(contact)
    for i,im in enumerate(h.slides):
        x=(i%4)*400;y=(i//4)*248
        contact.paste(im.resize((400,225)),(x,y));d.text((x+6,y+228),f'{i+1:02d}  '+CONTENT[i]['title'][:49],fill='black')
    contact.save(OUT/'contact_sheet.jpg',quality=93)
    main_seconds=sum(s['seconds'] for s in CONTENT)
    manuscript=['# Deformable Object Tracking — 逐頁中文報告文稿',
                '\n英文投影片／中文文稿；2026-10-13。主線19頁，建議約20分鐘，另有12頁備用，不計入主線。每節編號與PPTX及HTML一致。',
                '\n本版補上tracker與公開dataset的高層次介紹。第3、7、10–13頁先給整合背景的「20分鐘口述版」；其後的背景補充與原有實驗解讀為備查，不需全部逐字念。',
                '\n最新量化補充：第7與26頁是八模型六片PCK4；第11–13頁備註及第27–29頁是三個benchmark完整metric／CI／n；第30頁是材料四條件，第31頁是配對差值。數字來自sealed完成報表，非新增推論。',
                '\n所有六片人工觀察為質性 review；計算、oracle與提案另行標示。fresh cue96 在製作期間完成，因此以已完成結果呈現。',
                '\n影片示範以完整來源分數挑選 best case，不代表平均或困難事件；PPTX內嵌影片，PDF僅靜態版面預覽。']
    english=['# English slide text — exact deck correspondence']
    for i,s in enumerate(CONTENT,1):
        manuscript.extend([f'\n## Slide {i:02d} — {s["title"]}',
                           f'\n類別：{"備用" if s.get("backup") else "主線"}；建議時間：{s["seconds"]}秒。',
                           '\n'+s['notes'], '\n投影片重點：'+s['takeaway'],f'\n證據：`{s["source"]}`。'])
        english.extend([f'\n## Slide {i:02d} — {s["title"]}',*['\n'+x for x in h.all_text[i-1][4:]]])
    text='\n'.join(manuscript)+'\n'
    (DOC/'MANUSCRIPT_zh_TW.md').write_text(text)
    (OUT/'MANUSCRIPT_zh_TW.md').write_text(text)
    (OUT/'MANUSCRIPT_zh_TW.txt').write_text(re.sub(r'(?m)^#+\s*','',text).replace('`',''))
    (DOC/'SLIDE_TEXT_EN.md').write_text('\n'.join(english)+'\n')
    (DOC/'deck_content.json').write_text(json.dumps(CONTENT,ensure_ascii=False,indent=2)+'\n')
    companions=[]
    for i,s in enumerate(CONTENT,1):
        video=next((m for m in entries if m['slide']==i),None)
        body=f'<img class="page" src="previews/slide_{i:02d}.jpg" alt="{html.escape(s["title"])}">'
        if video:
            x,y,w,height=video['bounds']
            body+=f'<video controls playsinline preload="metadata" src="{video["file"]}" style="left:{x/h.SW*100:.5f}%;top:{y/h.SH*100:.5f}%;width:{w/h.SW*100:.5f}%;height:{height/h.SH*100:.5f}%"></video>'
        companions.append(f'<section class="slide" id="s{i}" data-notes="{html.escape(s["notes"],quote=True)}">{body}</section>')
    page='''<!doctype html><html lang="en"><meta charset="utf-8"><title>Deformable Object Tracking — Progress</title>
<style>body{margin:0;background:#e8eef2;font-family:Arial,sans-serif;color:#142d42}nav{padding:10px 20px;background:white;display:flex;gap:12px;align-items:center}button{padding:6px 13px;border:1px solid #c3d3df;background:white;border-radius:4px;cursor:pointer}.slide{position:relative;display:none;width:min(100vw,calc((100vh - 64px)*16/9));margin:0 auto}.slide.active{display:block}.page{display:block;width:100%}video{position:absolute;object-fit:contain;background:#f0f5f7}#notes{max-width:1000px;padding:24px;margin:auto;white-space:pre-wrap;line-height:1.8;background:white}#notes[hidden]{display:none}</style>
<nav><button onclick="go(-1)">← Previous</button><span id="counter"></span><button onclick="go(1)">Next →</button><button onclick="toggleNotes()">Chinese script</button><span>Arrow keys · click video to play · PDF is static</span></nav>'''+''.join(companions)+'''<article id="notes" hidden></article>
<script>const slides=[...document.querySelectorAll('.slide')];let n=0;function show(){slides.forEach((s,i)=>{s.classList.toggle('active',i===n);if(i!==n)s.querySelectorAll('video').forEach(v=>v.pause())});document.querySelector('#counter').textContent=`${n+1} / ${slides.length}`;document.querySelector('#notes').textContent=slides[n].dataset.notes;history.replaceState(null,'',`#s${n+1}`)}function go(d){n=Math.max(0,Math.min(slides.length-1,n+d));show()}function toggleNotes(){let el=document.querySelector('#notes');el.hidden=!el.hidden}document.addEventListener('keydown',e=>{if(['ArrowRight','PageDown'].includes(e.key)){e.preventDefault();go(1)}if(['ArrowLeft','PageUp'].includes(e.key)){e.preventDefault();go(-1)}});let m=location.hash.match(/^#s(\d+)$/);if(m)n=Math.max(0,Math.min(slides.length-1,Number(m[1])-1));show()</script></html>'''
    (OUT/'review.html').write_text(page)
    hashes={str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in [DOC/'quantitative_results.json',DOC/'overlay_manifest.json',briefing_path,ROOT/'reference/SIX_VIDEO_INSIGHTS_zh_TW.md',ROOT/'reference/RESEARCH_RESULTS_zh_TW.md',cue_marker,ROOT/'docs/experiments/2026-10-13-material-cues/results.json']}
    with zipfile.ZipFile(pptx) as z:
        assert z.testzip() is None
        assert len([p for p in z.namelist() if re.match(r'ppt/notesSlides/notesSlide\d+.xml$',p)])==len(CONTENT)
        videos=[p for p in z.namelist() if p.startswith('ppt/media/') and p.endswith('.mp4')]
        assert len(videos)==len(entries)==3
        for e in entries:
            expected=hashlib.sha256((OUT/e['file']).read_bytes()).hexdigest()
            assert any(hashlib.sha256(z.read(v)).hexdigest()==expected for v in videos)
    reopened=Presentation(pptx)
    assert len(reopened.slides)==len(CONTENT)
    for s in reopened.slides:
        assert any('\u4e00'<=c<='\u9fff' for c in s.notes_slide.notes_text_frame.text)
        for shape in s.shapes:
            assert shape.left>=0 and shape.top>=0
            assert shape.left+shape.width<=reopened.slide_width+Inches(.01)
            assert shape.top+shape.height<=reopened.slide_height+Inches(.01)
    validation=dict(status='passed',slides=len(CONTENT),main_slides=sum(not s.get('backup',False) for s in CONTENT),
                    main_suggested_seconds=main_seconds,embedded_movies=len(entries),notes='Chinese notes on all slides',
                    pptx_integrity='zip + reopen + bounds + embedded media hashes',native_office_playback='not tested in this environment',
                    pdf='static Pillow layout preview; not native Office rendering',captured_utc=datetime.now(timezone.utc).isoformat(),evidence_hashes=hashes)
    (OUT/'validation.json').write_text(json.dumps(validation,indent=2,ensure_ascii=False)+'\n')
    (OUT/'media_manifest.json').write_text(json.dumps(entries,indent=2,ensure_ascii=False)+'\n')
    (DOC/'README.md').write_text('# Research progress deck — 13 October 2026\n\n'
        'English slides with corresponding Chinese manuscript and embedded notes. '
        '19 main slides and 12 backup slides; main speaking budget '+str(main_seconds)+' seconds. '
        'The original six-video human review is retained on main slides 3–4 and backup slides 20–25.\n\n'
        'Build: `.venv/bin/python scripts/build_research_progress_presentation.py`. '
        'Outputs are local under `results/progress_report_20261013/`: editable PPTX, static PDF, '
        'playable `review.html`, text/Markdown manuscript, previews, and validation/media manifests.\n\n'
        'Desktop PowerPoint: enter Slide Show and click the embedded video. '
        'HTML: open `review.html` alongside its assets and previews; arrow keys change slides, '
        'the Chinese script button shows the corresponding manuscript. PDF cannot play video. '
        'Native Office rendering/playback was not available for validation.\n\n'
        '[Chinese manuscript](MANUSCRIPT_zh_TW.md) · [Complete quantitative results](QUANTITATIVE_RESULTS_zh_TW.md) · [Tracker / dataset background](TRACKER_DATASET_BRIEFINGS_zh_TW.md) · [English text](SLIDE_TEXT_EN.md) · '
        '[Media evidence](ASSETS_AND_EVIDENCE.md) · [Literature](LITERATURE_SOURCES.md).\n\n'
        'Public demonstrations are GT-selected best cases, not representative or inference-time selections. '
        'Scores describe full sources/datasets rather than the 12-second playback excerpts. '
        'Custom4 verifier is offline and uses four teachers. Fresh cue96 completed during deck creation; '
        'the earlier asset-audit pending snapshot is superseded for this experiment by its sealed completion marker. '
        'Next experiments and potential method are explicitly proposals.\n')
    for name in ['QUANTITATIVE_RESULTS_zh_TW.md','quantitative_results.json','six_clip_pck4.csv','public_benchmark_metrics.csv','cue_condition_means.csv']:
        shutil.copy2(DOC/name,OUT/name)
    bundle=OUT/'Progress_Report_Package.zip'
    files=sorted(p for p in OUT.rglob('*') if p.is_file() and p!=bundle)
    with zipfile.ZipFile(bundle,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in files:z.write(p,p.relative_to(OUT))
    print(json.dumps(validation,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
