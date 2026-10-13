# Progress report design and outline

User confirmed: English slides, Chinese speaker notes; roughly20minutes; simple
visual design. FIRST slide is a substantive high-level progress summary, not a
standalone cover. This file plans the deck; no final PPTX/Slides is authored yet.
Parallel evidence/media agent: Boole. Its separate outputs are
ASSETS_AND_EVIDENCE.md and overlay_manifest.json.

## Main message

大問題：Deformable Object Tracking。
小問題：給定初始材料點query，在大幅形變、遮擋或出界後，如何找回同一材料位置，
並在後續運動中維持其身分？位置暫時不確定可以接受，但不能把合理外觀的另一點
默認成原點。對真正不可觀測的身分保留不確定性，而非強行宣稱認對。

English framing: **Preserve material identity during uncertainty, and verify it
before reattachment.** This is a research objective, not an achieved guarantee.

## Slide 1: exact layout and proposed English copy

Title: **Research Progress: Diagnosing Material-Point Tracking Failures**

Three equal columns on a white background. Numbered01/02/03, one bold heading,
two short bullets per column, one small status/evidence tag. No bibliography wall.

**01 · Finer-Grained Diagnostics**
- Reviewed failure events and added denser labels.
- Compared stronger trackers and controlled re-query experiments.
Tag: Six original clips; position, visibility and persistence evaluated separately.

**02 · Larger-Scale Experiments**
- Expanded evaluation to DOT, RoboTAP and VR-Folding.
- Measured candidate availability, large-motion errors and re-detection.
Tag:72-source benchmark; six tracker systems and a custom4 verifier.

**03 · Related Work & Next Direction**
- Connected identity anchors, multiple hypotheses and verified re-detection.
- Defined a material-aware uncertainty and reattachment research direction.
Tag: TAPTRv3 / GenPT / MFTIQ; proposed method, not yet validated.

Bottom strip: **Current focus: Recover the original material point after
deformation and temporary loss of visibility.**

中文講稿約50秒：這幾週主要做了三件事。第一，從原本「六片跑tracker」深入到
事件與材料身分的細看，補更密的標註，分開位置、可見性與後續追蹤。第二，擴展到
三個公開GT來源，檢查這些現象是否只存在於我們的影片。第三，閱讀更直接針對
身分保留、位置不確定與重新辨識的研究，把下一步收斂到保留材料點身分、用足夠
證據重新接回。接下來會沿著觀察→假說→驗證→結果介紹，而不是再做一整輪文獻review。

## Main deck:16slides,19:30 content plus0:30 transition buffer

| # | English slide title | 中文內容與單頁要點 | Visual | Time |
|---|---|---|---|---|
| 1 | Research Progress at a Glance | 上述三區塊；直接說這幾週做了什麼 | Three-column summary | 0:50 |
| 2 | Our Starting Point: Six Annotated Videos | rigid3＋deformable3、23queries；已有4tracker；僅作development | Six thumbnails, minimal labels | 0:50 |
| 3 | Recurring Failure Modes from Close Inspection | 點吸在背景、false-hidden、遮擋後錯點／無恢復；rigid亦失敗，不能直接歸因形變 | Two short examples plus3failure labels | 1:40 |
| 4 | A Narrower Problem: Material-Point Identity Recovery | 身分、位置、visibility分開；同semantic corner或點在布上不足以保證原材料點 | Original point→uncertainty→candidate ambiguity diagram | 1:10 |
| 5 | Denser Labels Reveal What Happens After Recovery | 初始短窗不足；標再出現與後續移動；擦桌37/25個visible樣本，unknown不硬補GT | Event timeline and annotation stills | 1:15 |
| 6 | Stronger Trackers: Improvements and Persistent Failures | Paper towel：DINOv3-2為2.53%、R65.82%；shirt有改善；擦桌密集兩窗8tracker皆0；不同metric/reference不混用 | Small3deformable×4newmodel table | 1:20 |
| 7 | A Correct Re-query Can Restore Local Tracking | wiping GT282＋fresh state，All/Co283–306皆24/24；固定anchor0/24，移動約285working pixels；位置／appearance／state仍耦合 | Same-window original vs oracle demo | 1:45 |
| 8 | Hypotheses and What We Have Tested | 座標映射、初始化、候選不足、state／記憶、紋理、時間因素；分類supported/open，不將零admission說成memory無效 | Compact hypothesis/evidence table | 1:10 |
| 9 | Scaling with Public Ground Truth | DOT/Robo/VR各自GT、query、source-unit與限制；PCK4、correct+visible、moving、AJ_RD；不能混成官方全榜 | Three-dataset comparison cards | 0:50 |
| 10 | DOT: High Scores with Limited Large-Motion Coverage | 整體99.7–100%，stationary98.83%、moving僅n1；最佳case不能代表恢復難度 | Best overlay+model/scene labels+smallmacro summary | 1:00 |
| 11 | RoboTAP: Stronger Real-World Tracking | All94.04%、verifier95.16%、R92.67%；R比DINOv3-2+5.36pp，CI2.98–8.24；mixed roles/custom subset | Best overlay+model/scene labels+smallcomparison | 1:15 |
| 12 | VR-Folding: Large-Motion Recovery Remains Difficult | verifieroverall69.18%但moving3.72%；Roverall66.19%但moving1.43%；新cloth-only render，8heldoutassets | Best overlay+fullclip versusmoving statistics | 1:25 |
| 13 | Separate Candidate Availability from Reliable Selection | 四候選VRmovingunion10.88%是GT上限；六候選診斷待做；位置正確仍可能判hidden；wrongconfidentreattachment是待測目標 | Candidate→verification→reattachment diagram | 1:05 |
| 14 | Related Work That Shapes Our Next Question | TAPTRv3:initialanchor；GenPT:multimodalflowmatching；MFTIQ:independentquality。ReTracker／canonical methods作補充，不占review大量時間 | Three-column prior-work map | 1:15 |
| 15 | Controlled Experiments in Progress | uniform/texture×1/3identical-imageupdates、12新assets、2trackers、96runs；若完整score未完成只呈設計，不填部分mean | 2×2factorial diagram withdatedstatus | 0:50 |
| 16 | Potential Direction: Identity-Preserving Uncertainty | stableidentityanchor＋material-awarelatent＋flowmatching/diffusion假設＋accept/reject驗證；既有方法比較與四類驗收 | One architecture sketch plus3nextsteps | 1:50 |

Video playback is included in the stated slide time. Use declared8–12second
excerpts, not71secondfullclips; keep full originals linked/in backup. Metrics are
full-source values, never silently measured only on an appealing excerpt.

## Future idea: what will and will not be claimed

Proposed pipeline:

Initial query identity anchor + observed RGB history / estimated material context
→ identity-conditioned multi-hypothesis position/correspondence representation
→ flow matching or diffusion samples
→ material-evidence verification and accept / retain alternatives
→ continued tracking with protected memory.

Representation learning可利用同材料點跨形變的positive pairs，以及外觀相似但不同
材料點／contact-layer的hard negatives；GT只用於分離的training/reference，推論不讀
未來GT。初始anchor不能被錯誤candidate更新覆蓋。候選不確定時保留原query身分與
多個假設，證據不足時延後接受，而不是用錯誤點替代。

GenPT已使用flow matching產生多模態point trajectories，不能把flow/diffusion或
multiple hypotheses本身當novelty。TAPTRv3也已有initial content anchor與visibility-aware
history；MFTIQ與已測custom4verifier已有候選品質驗證。可能的新研究點是material
neighborhood／層次身分證據如何改善接受決策；目前尚未實作或驗證。

要和簡單Gaussian／mixture／heatmap uncertainty對照，確保複雜generative模型的收益。
多樣sample不自動等於calibrated uncertainty；高oracle best-of-K不等於會選對。
若只能生成合理但錯誤軌跡、或靠全部拒絕降低錯接率，驗收不通過。

Four evaluation blocks:
- Material/canonical correspondence error where output and GT support it; 2D
  projection or cycle consistency alone cannot certify physical identity.
- Confident wrong reattachment rate, with calibration checks.
- Recovery delay and post-recovery survival on dense, knownGT; exported-frame units.
- Accepted tracking coverage versus error, to expose the reject-everything strategy.

## Dataset video labels and best-case policy

Each dataset page must display dataset, model, source/sceneID, split, selection
criterion, sourcePCK4, movingPCK4/count and temporal access. GTgreen/predmagenta;
hollow=predictedhidden. Offlinecustom4verifier must be labelled offline/custom4.
Use agent's audited selection inoverlay_manifest.json, not guesswork.
Caption: **Illustrative best case; dataset-level results shown separately.**
An optional failure still or shortsegment provides the boundary; don't hide it.

## Visual design

16:9white canvas, dark text, one blue/teal accent. Title32–36pt, text20–24pt;
maximum3shortbullets. Videos use roughly70%ofslidearea, evidence/limitation onright.
Data pages show atmostonecompacttable/chart, exactdenominator in a visible footnote.
Use consistent source/reference markers rather than API/code/build details.
No heavy gradients, decorative stockphotos or animatedtransition effects.
Chinese speaker notes explain claims and caveats; English canvas remains concise.

Backup3–4pages: full6cliptable, completepublicmetrics/CI, GT/identity/visibility
contract, extendedpriorwork/next-experiment details. These don't count toward20min.

## Verified primary literature for slide14/16 and backups

- [TAPTRv3](https://arxiv.org/html/2411.18671): initial content anchor,
  visibility-aware temporal attention. Globalmatching in the paper is scene-cut
  triggered; do not imply everytrackingfailure invokes it. ICLR2026 proceedings verified.
- [MFTIQ](https://arxiv.org/html/2411.09551): independent correspondence-quality
  estimation, separatefromflow chaining; not a guaranteeofphysicalmaterialidentity.
- [GenPT](https://arxiv.org/html/2510.20951v1): multimodaltrajectories viaflowmatching;
  Table1/2 and§5.2showgapbetweenconfidence-guided andGT-oracleselection.
- [ReTracker](https://www.openaccess.thecvf.com/content/ICCV2025/papers/Tan_ReTracker_Exploring_Image_Matching_for_Robust_Online_Any_Point_Tracking_ICCV_2025_paper.pdf):
  onlineglobalmatching/history/localrefinement. Localcheckpointdownloadfailed;
  not a modelwehaveevaluated. Specificconfidence-trigger detailsrequire supplementcheck.
- [GarmentTracking](https://arxiv.org/abs/2303.13913): canonical/task-spacegarmentpose
  frompointcloudsequence; strongerstructure/initialization assumptions thanarbitraryRGBqueries.
- [OmniMotion](https://openaccess.thecvf.com/content/ICCV2023/html/Wang_Tracking_Everything_Everywhere_All_at_Once_ICCV_2023_paper.html):
  test-timecanonicalvolume/bijections; consistencydoesnotbyitselfcertifyphysicalmaterialidentity.
- TAPNext++ AJ_RD alreadyincludedinourresults. Itmeasures2Dre-detectionunderknownGT,
  notsurface-sideidentity. PreserveunknownlabelsandproperGT-onlyoraclemarkers.

Literature-derived capabilities and our material-specific proposal must remain
separate. ReadableMFTIQ/TAPTRarXivHTMLwasusedafterCVF/OpenReviewPDFaccessissues;
no unverifiedsection-specificassertionsarepromotedfromtheuser'ssummaryalone.

## Scope of first delivery

This outline implements the user request to describe slide design first. It is
not a newly trained tracking model or an authored final deck. The assistant
maintains experiment work separately; the parallel agent only prepares verified
media/evidence. No permission flow is inferred: the next authoring phase will
follow this English-slide/Chinese-note structure when requested to build it.
