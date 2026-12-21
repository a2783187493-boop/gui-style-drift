# What does not fix style drift (negative results)

All numbers are gated accuracy on the same protocol as the main README
(Solfan 0.8B, deploy prompt, lp_thresh −0.35, item zoom as stated).

## 1) Text-side rewrites of the same target (SS-Pro 250 / SSv2 desktop 334 short-v0 baseline .9162)

| intervention | SS-Pro 250 gated | SSv2 desktop 334 gated | source |
|---|---:|---:|---|
| short baseline | .4933 | .9162 | short_v2 |
| expansion (make it a fuller instruction) | .4933 (Δ 0.0) | .8581 (−1.33pp) | `EXPAND_VERDICT.md` |
| keep original wording + shorten | .5511 | .8990 | `KEEP_KEEPTERSE_VERDICT.md` |
| keep_terse (best text-side arm) | .5668 (−1.33pp vs orig .580) | .9261 (−4.09pp vs orig .9671) | same |
| polite wrapper | .4888 | .8603 | `WRAPPER_VERDICT.md` |
| clean action phrasing (no quotes) | — (SS-Pro full: .5931, −0.02pp) | — | `CLEAN_ACTION_VERDICT.md` |
| label-anchored action (exact quoted label) | — (SS-Pro full: .5594, −3.39pp; PB pro .5783, −3.97pp) | .8851 (−2.76pp) | `CLEAN_ACTION_VERDICT.md` |

None matched the original instruction; keep/keep_terse are the only partial recoveries and both
remain below the original on every benchmark tested (and below on PointerBench: keep_terse
−3.0pp pro / −4.2pp text).

## 2) Screenshot-aware instruction enrichment (SSv2 desktop 334 short-v0 .9162)

| arm | gated | Δ vs short v0 |
|---|---:|---:|
| Arm A — Qwen4-35B vision rewrite | .9311 | +1.50pp (95% CI −1.80..+4.79) — STOP-LOSS (pre-registered SUCCESS ≥ .9462) |
| Arm B — Apple Vision OCR + Qwen4 text | .8084 | −10.78pp (OCR misidentifies targets) |
| Arm C — Qwen3-VL-8B rewrite | .9102 | −0.60pp (CI −4.19..+2.99) |
| plain length control (15.4 words, no visual details) | .8952 | −2.10pp (CI −4.79..+0.90) |

Pre-registrations: `*_PREREG.md` in the original project; summary in `ENRICH_PILOT_ANALYSIS.json`.

## 3) Hidden-state abstention probe (separate line, same lesson)

A probe over hidden states of the 0.8B model (sealed AUC 0.965–0.972, ClickWise AUC .79–.84) failed
to become deployable: (i) under the deploy prompt its score distribution shifts below threshold
(0/250 false refusals); (ii) calibration with 450 in-domain rows is unstable (bootstrap pass rate
0.49–0.69 < 0.80) and remains unstable with 7,158 expanded rows (0.31–0.57); (iii) paraphrased
instructions inflate its false-refusal rate to 19–31% at the calibrated threshold. → probe line closed.

## Takeaway

Instruction-level rewriting, longer phrasing, quoting the label, or adding screenshot-grounded
detail does not restore the original-instruction accuracy. Closing the style-drift gap appears to
need model-side training (or stronger grounders), not prompt/response engineering.
