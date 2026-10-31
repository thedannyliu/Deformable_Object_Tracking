# Joint visualization

Status: completed; 96 held-out assets. [Numerical tables](RESULTS.md).

![Aggregate comparison](assets/aggregate.png)

[Six-model synchronized video](assets/six_models.mp4) · [Four fixed timestamps](assets/six_models_contact.png) · [Selection audit](assets/selection.json)

Example: **00881_Skirt_000071**, uniform appearance. Same RGB, source frames and16query IDs in all six panels. Rings show visible GT; squares show predicted-visible points; crosses show predicted-hidden locations. Hidden predictions remain visible in this diagnostic so localization errors are not concealed.

The example was selected after scoring for above-median model separation and agreement with aggregate ordering, then proximity to the six-model aggregate scores. This is an illustrative outcome-selected example, not independent evidence. Ordering agreement: 100%; fallback used: False. Full candidate statistics and exact rule are in the selection audit. Snapshot times are fixed at start, one-third, two-thirds and end. Video plays at8exported observations/sec, not source capture FPS.
