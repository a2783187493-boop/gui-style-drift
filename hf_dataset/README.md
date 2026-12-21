---
license: cc-by-4.0
language:
- en
size_categories:
- 1K<n<10K
tags:
- gui-grounding
- computer-use
- paraphrase
- robustness
---

# GUI Style Drift — paraphrase variants for GUI grounding instructions

Paraphrased instructions for three GUI-grounding benchmarks, used to measure how much
a deployed small GUI grounder degrades when instructions are re-phrased:
**short/terse**, **mix/casual**, and **long/verbose** (≈3 variants per style per item).

## Files

| file | items | variants (short / mix / long) | source benchmark |
|---|---:|---|---|
| `data/sspro_full.jsonl` | 1,581 | 4,241 / 4,406 / 4,740 | ScreenSpot-Pro (full) |
| `data/ssv2_full.jsonl` | 1,272 | 3,499 / 3,529 / 3,812 | ScreenSpot-v2 (full: desktop + mobile + web) |
| `data/pointerbench_pro.jsonl` | 500 | 1,408 / 1,388 / 1,500 | PointerBench (pro subset) |

Each JSON line:
```json
{"i": 0, "instruction": "<original instruction>", "platform": "<platform/src>",
 "styles": {"short": ["..."], "mix": ["..."], "long": ["..."]}}
```
`i` is the item index in the original benchmark order; join with the official annotation files
for screenshots and target boxes (this dataset contains instruction text only).
Variants identical to the original instruction were dropped; LLM-generation failures excluded.

## Headline results (Solfan 0.8B, deploy prompt, zoom-gated, gated accuracy)

| benchmark | orig | mix | long | short |
|---|---:|---:|---:|---:|
| ScreenSpot-Pro full 1,581 | .5933 | .5713 | .5707 | **.5046 (−8.9pp)** |
| ScreenSpot-v2 full 1,272 | .9127 | .8702 | .8707 | **.8142 (−9.5pp)** |
| PointerBench pro 500 | .6180 | .5310 | .5573 | **.4744 (−13.5pp)** |

- Short/terse paraphrases hurt most; on PointerBench the `sheets`/`text` subsets are nearly
  insensitive while `pro` drifts heavily.
- Zoom gating is split-dependent: zoom hurts **mobile** (SSv2: −1.8pp orig) and
  **PointerBench sheets** (−6.6pp) — disable zoom there.
- A VLM faithfulness judge rates 80.7% of short paraphrases as still unambiguous to the target;
  ~73% of short-paraphrase errors occur on those faithful instructions.

See the GitHub repo **[a2783187493-boop/gui-style-drift](https://github.com/a2783187493-boop/gui-style-drift)** for charts, analysis scripts and the "what didn't help"
negative results (expansion / keep / keep_terse / wrapper / action phrasing / screenshot-aware and
OCR enrichment / plain length control — all ≤ baseline).

## How it was made

- Paraphrase generator: Qwen4-35B-A3B (chat), 3 registers/style, 3 variants/item; prompts in the repo.
- Evaluation: open 0.8B GUI grounder (Solfan), deploy system prompt, zoom gating (`lp_thresh=-0.35`,
  zoom ratio 0.4 for ScreenSpot-Pro, 0.5 for SSv2/PointerBench); exact protocol in the repo scripts.
- Faithfulness judge: kimi-k3.1-pro VLM, prompt "does the shortened instruction still unambiguously
  identify the boxed target?" (`results/short_fidelity_kimi-k3.1-pro.jsonl`).

## Licensing

Paraphrase text: CC-BY-4.0. The original instructions/screenshots belong to their respective
benchmarks (ScreenSpot-Pro, ScreenSpot-v2, PointerBench) — follow their licences; research use.