# DINOv3 matched comparison：整批評分完成

144newmodel runs /72sources全部成功；與四既有基線同source/query/GT比較共432scored rows。以下是完整評分，overlay仍生成中。兩個新模型均為causal memory72、query support0、seed0、原生config與FP32 reference attention；不是compiled-kernel速度benchmark。

| Dataset | Model | Held-out來源 | PCK4 | Correct+visible4 | 大位移PCK4／來源數 |
|---|---|---:|---:|---:|---:|
| DOT | trackon2_dinov3 | 20 | 99.82% | 99.76% | 100.00% /1 |
| DOT | trackonr | 20 | 99.96% | 99.88% | 100.00% /1 |
| RoboTAP | trackon2_dinov3 | 29 | 87.31% | 85.54% | 65.60% /20 |
| RoboTAP | trackonr | 29 | 92.67% | 91.93% | 78.15% /20 |
| VR-Folding-rendered-material-ray-v2 | trackon2_dinov3 | 8 | 62.30% | 52.04% | 4.13% /8 |
| VR-Folding-rendered-material-ray-v2 | trackonr | 8 | 66.19% | 60.77% | 1.43% /8 |

| Source-paired PCK4差值 | n | 平均／95% descriptive CI（pp） |
|---|---:|---|
| DOT：trackonr minus trackon2_dinov3 | 20 | 0.14 [0.08, 0.19] |
| DOT：trackon2_dinov3 minus trackon2 | 20 | 0.13 [0.05, 0.21] |
| RoboTAP：trackonr minus trackon2_dinov3 | 29 | 5.36 [2.98, 8.24] |
| RoboTAP：trackon2_dinov3 minus trackon2 | 29 | -0.92 [-2.86, 1.21] |
| VR-Folding-rendered-material-ray-v2：trackonr minus trackon2_dinov3 | 8 | 3.88 [1.68, 6.03] |
| VR-Folding-rendered-material-ray-v2：trackon2_dinov3 minus trackon2 | 8 | -1.90 [-5.28, 1.63] |

Robo：R相對DINOv3-2的PCK4增加5.36pp（CI2.98–8.24）；此為探索性released-system比較，沒有隔離單一訓練因素。VR整体R66.19%、DINOv3-262.30%，但大位移R只有1.43%、DINOv3-24.13%，没有支持「更強student已解材料恢復」的結論。

R-vs-DINOv3-2共用固定ViT-S+backbone／architecture／config，但task-trained checkpoints不同。DINOv2-vs-DINOv3 systems也不同training/checkpoints；Robo／VR配對CI跨0，不能把此測量說成encoder-only benefit或證明DINOv3必然更好。DOT只有1個大位移來源，無CI。VR為8個asset的新uniform cloth-only render，非官方原生RGBbenchmark。

[統一數字與洞見](../../../reference/RESEARCH_RESULTS_zh_TW.md)；[scored_stage](dinov3_scored_stage.json)記錄完整分數／CI與每列GT/prediction hash；[paired effects](dinov3_scored_matched_effects.json)。未來complete pipeline的overlay版report是同一批資料，不能當新獨立樣本。
