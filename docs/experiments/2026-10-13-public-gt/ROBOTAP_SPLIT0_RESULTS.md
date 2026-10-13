# RoboTAP split0 custom-subset results

All32preselected trial groups ×4models=128jobs completed.29groups heldout relative to frozen configuration,3smoke development; prior2pilot groups excluded. One camera per conservative trial group. This is NOT official265-video benchmark or fullfirst-visible query evaluation. Pointroles mixobject/background/fixtures.

| Method | PCK4 source macro (29groups) | Large-displacement PCK4 (20groups) | AJ_RD (23eligible groups) |
|---|---|---|---|
| alltracker | 94.0% [90.0%,97.4%] | 86.2% [80.5%,91.3%] | 59.9% [50.0%,68.9%] |
| cotracker3_online | 92.9% [88.5%,96.7%] | 81.6% [73.6%,89.2%] | 52.3% [41.1%,62.3%] |
| tapnextpp | 86.9% [79.1%,93.1%] | 55.8% [42.1%,68.9%] | 41.9% [32.4%,51.8%] |
| trackon2 | 88.2% [82.9%,92.7%] | 75.6% [66.7%,84.5%] | 40.8% [30.6%,52.0%] |

95% source bootstrap intervals,seed0,2000resamples; descriptive, no significance/ranking claim. Position scores include hidden predictions. Large-displacement means >=16normalized pixels from originalquery, not physicalspeed/deformation. AJ_RD is pinnedofficialfunction oncomplete-knownvisibility timelines, eligible record-duration events, fulltail. No-eventsources are notzero.

## What this supports

With exactinitialGT, many clips are trackable. The difficult regimes are not captured by wholeclip PCKalone: motionstrata andpost-reappearance performance remain lower. This supports event-focused diagnosis, not a causal statement that deformation or memory is responsible.

Four-tracker privileged candidate union PCK4 is 98.2% [97.0%,99.2%]. For large-displacement points it is 95.1% [92.4%,97.5%]. The per-frame union exceeds the privileged bestsinglemodel pergroup by 2.6% [1.0%,4.5%] (difference units). This shows candidatecomplementarity, not an achievable learnedverifier result. Remaining all-candidate failures need proposal generation, not only re-ranking.

Agent-inspected four-frame contact sheets: plush2 includesfixedfixture points andtoy points; sketchy3 includescloth/rope manipulation. Qualitative observation only; noGTedit. Userreview remainsimportant for visibility/materialinterpretation.

[Compact measured evidence](robotap_split0_results.json). The full four-baseline batch, initialization/oracle controls and corrected VR references are completed. CNN verifier72clips completed; DINOv3 access is authorized and its matched public expansion is running. See [consolidated results](../../../reference/RESEARCH_RESULTS_zh_TW.md) for dated current evidence; this file retains the original RoboTAP subset analysis.
