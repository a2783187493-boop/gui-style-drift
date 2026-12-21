# GUI Style Drift — instruction paraphrases break small GUI grounders

[![HTML](https://img.shields.io/badge/Hugging%20Face-dataset-yellow)](https://huggingface.co/datasets/super236985/gui-style-drift)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

**A benchmark + dataset measuring what happens when GUI-grounding instructions are re-phrased.**
We paraphrased the instructions of three popular GUI-grounding benchmarks into three styles
(short/terse, mix/casual, long/verbose) and evaluated a deployed 0.8B GUI grounder
(Solfan 0.8B, deploy prompt, zoom-gated). Terse paraphrases cost **9–11 accuracy points**,
consistently across benchmarks — and none of the text-side mitigations we tried recover it.

![overview chart](charts/overview.svg)

## TL;DR

- **Style drift is large and systematic.** Gated accuracy drops **−9.1 to −11.0 pp** on terse (short)
  paraphrases, **−2 to −6 pp** on mix/long paraphrases — across ScreenSpot-Pro full (1,581),
  ScreenSpot-Pro 250, ScreenSpot-v2 full (1,272), ScreenSpot-v2 desktop (334) and PointerBench pro (500).
- **Terse = information loss + style shift.** A VLM judge rates 80.7% of short paraphrases as still
  faithful to the ground-truth target. Errors concentrate on unfaithful instructions (17% hit rate vs
  47.5% when faithful), yet **~73% of short-paraphrase failures happen on instructions that are still
  unambiguous** — so it is not only missing words.
- **Zoom gating is split-dependent.** Zoom helps desktop/web/SS-Pro but **hurts mobile**
  (orig −1.8 pp; short −2.8 pp) and **PointerBench sheets** (−6.6 pp). Disable zoom there for free.
- **Length/verbosity is not the cause.** A plain length-matched control (15.4 words, no visual cues)
  also scores below the terse baseline (−2.1 pp).
- **Nothing text-side we tried fixes it.** Expansion, keep-original-phrasing, keep-terse, polite wrapper,
  clean action phrasing, quoted-label action, screenshot-aware enrichment (3 VLM arms) and OCR-enrichment
  all scored ≤ baseline. Details in [`NOTHING_HELPS.md`](NOTHING_HELPS.md).

## Results (gated accuracy · Solfan 0.8B · deploy prompt · lp_thresh −0.35)

**ScreenSpot-Pro full 1,581** (orig: single .5376 / gated .5933)

| style | variants | single | gated | Δ gated vs orig |
|---|---:|---:|---:|---:|
| orig | 1,581 | .5376 | .5933 | — |
| mix | 4,406 | .5030 | .5713 | −2.20pp |
| long | 4,740 | .5030 | .5707 | −2.26pp |
| **short** | 4,241 | .4508 | **.5046** | **−8.87pp** |

**SSv2 full 1,272** (orig: single .9135 / gated .9127)

| style | variants | single | gated | Δ gated vs orig (paired) |
|---|---:|---:|---:|---:|
| orig | 1,272 | .9135 | .9127 | — |
| mix | 3,529 | .8875 | .8702 | −4.05pp |
| long | 3,812 | .8848 | .8707 | −4.19pp |
| **short** | 3,499 | .8234 | **.8142** | **−9.50pp** |

**PointerBench pro 500** (orig: single .5700 / gated .6180 · 5090 vLLM)

| style | variants | single | gated | Δ gated vs orig (paired) |
|---|---:|---:|---:|---:|
| orig | 500 | .5700 | .6180 | — |
| mix | 1,388 | .4935 | .5310 | −7.63pp |
| long | 1,500 | .5173 | .5573 | −6.07pp |
| **short** | 1,408 | .4361 | **.4744** | **−13.53pp** |

**Subset runs** (same protocol, earlier run; SS-Pro 250 / SSv2 desktop 334):

| benchmark | orig gated | mix | long | short |
|---|---:|---:|---:|---:|
| ScreenSpot-Pro 250 | .6040 | .5464 (−5.7) | .5674 (−3.7) | **.4933 (−11.0)** |
| SSv2 desktop 334 | .9641 | .9133 (−5.0) | .9012 (−6.3) | **.8714 (−9.4)** |

**PointerBench task-type split.** Style drift is task-dependent: pro (general UI tasks) drifts
heavily, while sheets/text subsets are nearly invariant to paraphrasing (|Δ| ≤ 1.8pp).

Per-platform drops (SS-Pro full, short, gated): macOS −12.0pp · Linux −12.6pp · Windows −6.8pp.
Per-UI-type: text −11.8pp · icon −4.0pp.
Per-slot: registrations get worse in order (`short v0 −4.0 / v1 −10.4 / v2 −13.9 pp`); the most
compressed register (bare label / 1–3 words) is worst.

## Zoom policy — one free fix

![zoom policy](charts/zoom_policy.svg)

| benchmark / split | zoom effect (gated − single), orig | short |
|---|---:|---:|
| SSv2 desktop (334) | +0.90pp | +0.78pp |
| SSv2 web | +1.14pp | −0.08pp |
| **SSv2 mobile** | **−1.80pp** | **−2.77pp** |
| PointerBench pro | +4.8pp | — |
| **PointerBench sheets** | **−6.6pp** | — |
| PointerBench text | +9.8pp | — |

→ Keep zoom on desktop / web / SS-Pro / PointerBench-pro; **turn zoom off on mobile and PointerBench sheets**.

## Faithfulness: is it just missing words?

![faithfulness](charts/faithfulness.svg)

- VLM judge (kimi-k3.1-pro, same prompt as the grounding protocol): *"does the short instruction still
  unambiguously identify the boxed target?"* → **80.7% faithful** (550/600 parsed, ScreenSpot-Pro full short sample).
- Faithful rate is 92.1% among items Solfan gets right vs 72.6% among items it gets wrong.
- Single-pass hit rate by judge label: **47.5% (faithful) vs 17.0% (unfaithful)**.
- ⇒ ~27% of short-paraphrase errors co-occur with information loss; the rest are same-target-but-styled
  failures. Neither class is fixed by text-side tricks below.

## What we tried (and what did not help)

| attempt | result |
|---|---|
| instruction expansion (Qwen4) | recovery 0.0% (SS-Pro 250 short) |
| keep original wording + shorten (`keep` / `keep_terse`) | −4.3 / −1.3pp (SS-Pro 250), −6.5 / −4.1pp (SSv2 desk), keep_terse −3.0~−4.2pp (PointerBench) |
| polite wrapper | −0.45 to −1.7pp vs short |
| clean action phrasing | −0.02pp (SS-Pro full), −1.1pp (PB pro) |
| label-anchored action (quoted exact labels) | −3.4pp (SS-Pro full), −4.0pp (PB pro) |
| screenshot-aware enrichment (Qwen4-vision / OCR+Qwen4 / Qwen3-VL-8B) | +1.5pp (CI −1.8..+4.8) / −10.8pp / −0.6pp (CI −4.2..+3.0) |
| plain length control (no visual cues) | −2.1pp |

All arms tested on SSv2-desktop-334 short-v0 (baseline .9162) except where noted.
See [`NOTHING_HELPS.md`](NOTHING_HELPS.md).

## Dataset

`hf_dataset/data/` (also on Hugging Face: **[super236985/gui-style-drift](https://huggingface.co/datasets/super236985/gui-style-drift)**):

| file | items | variants (short / mix / long) |
|---|---:|---|
| `sspro_full.jsonl` | 1,581 | 4,241 / 4,406 / 4,740 |
| `ssv2_full.jsonl` | 1,272 | 3,499 / 3,529 / 3,812 |
| `pointerbench_pro.jsonl` | 500 | 1,408 / 1,388 / 1,500 |

Each line: `{"i": int, "instruction": str, "platform": str, "styles": {"short": [...], "mix": [...], "long": [...]}}`.
Paraphrases were generated with Qwen4-35B-A3B (3 registers per style); variants equal to the original
were dropped. `i` aligns with the original benchmark order (join with the official annotations).

**Evaluation results** (per-record, with predictions) are in `results/`:
`style_drift_ssprofull_solfan.json`, `style_drift_ssv2full_solfan.json`, `style_drift_solfan.json`,
`pointerbench_solfan_5090.json`, `short_fidelity_kimi-k3.1-pro.jsonl`, `ENRICH_PILOT_ANALYSIS.json`.

## Reproduce

```bash
# 1) paraphrase generation (see scripts/ for the builders):
#    Qwen4-35B-A3B, 3 registers/style; prompts: see scripts/*builder*.py
# 2) evaluation is protocol-identical to the deploy baseline of a fixed open grounder:
#    Solfan 0.8B + deploy system prompt, zoom gating: lp_thresh=-0.35, zoom_ratio 0.4 (SS-Pro) / 0.5 (SSv2/PB)
python scripts/eval_style_drift_jobs_5090.py --jobs jobs.jsonl --out out.json --jsonl out.jsonl
# 3) analysis
python scripts/analyze_ssprofull_short.py
python scripts/analyze_zoom_policy_ssv2full.py
```

## Limitations & notes

- One model family (Solfan 0.8B) + one deploy protocol. The absolute numbers are specific; the *effect*
  (short-paraphrase drop of ~9–11pp) was consistent across 4 benchmarks and two engines (vLLM vs
  transformers: ≤1.2pp difference on the same items).
- Paraphrases are LLM-generated (≈2.7 variants per item per style); slots are not perfectly equal.
- The original instructions/images belong to their respective benchmarks; this repo releases only the
  paraphrased instruction text. Use follows the original benchmark licences (research use).
- Judge labels come from a single strong VLM (kimi-k3.1-pro) — treat them as approximate.

## License

- Code: MIT (see `LICENSE`)
- Paraphrase text: CC-BY-4.0; original instructions/images follow their source benchmarks.

## Citation

```bibtex
@misc{gui-style-drift-2026,
  title  = {GUI Style Drift: instruction paraphrases break small GUI grounders},
  year   = {2026},
  note   = {Benchmark, dataset and negative results on text-side mitigations}
}
```

## Companion

- **[skydive-grounder](https://github.com/a2783187493-boop/skydive-grounder)** — the recipe behind the grounder
  evaluated here: UI-Venus-1.5-2B → 67.68% ScreenSpot-Pro full / 93.95% ScreenSpot-v2 full,
  and Solfan 0.8B gated zoom → 61.23% ScreenSpot-Pro full.
- **[skydive-lite](https://github.com/a2783187493-boop/skydive-lite)** — the umbrella repo: the full open-source stack (8 repos, architecture, status).
