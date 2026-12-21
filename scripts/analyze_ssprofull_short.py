#!/usr/bin/env python3
"""Summarize SS-Pro full 1,581 orig vs short (4,241) style-drift results."""
import json
from collections import defaultdict

d = json.load(open('style_drift/style_drift_ssprofull_solfan.json'))
pb = d['summary']['per_bench_style']['ssprofull']
o, s = pb['orig'], pb['short']

def row(name, a, b):
    if a is None or b is None:
        return f"| {name} | — | — | — |"
    return f"| {name} | {a['n']} | {a['acc_single']:.4f} / {a['acc_gated']:.4f} | {b['acc_single']:.4f} / {b['acc_gated']:.4f} | {(b['acc_gated']-a['acc_gated'])*100:+.2f}pp |"

lines = []
lines.append("# Style drift — SS-Pro full 1,581: orig vs short (Qwen4 short_v2, 3-slots)")
lines.append("")
lines.append("2026-12-21 05:24–05:42 CST, cpod5090 vLLM Solfan 0.8B, deploy sys prompt + `Locate the UI element for: {instruction}`, T=0, max_tokens=24 stop=`}`, lp_thresh −0.35, item zoom 0.4, 24 workers.")
lines.append("")
lines.append(f"- records: **{d['n_records']}** (orig {o['n']} + short {s['n']}); **n_err=0**; 5,822 jobs in 1,098s (~5.3 jobs/s)")
lines.append(f"- **orig**: single **{o['acc_single']:.4f}** / gated **{o['acc_gated']:.4f}**; zoomed {o['zoomed_frac']*100:.1f}% (rescue {o['zoom_rescue']} / broken {o['zoom_broken']}, net {o['zoom_net']:+d})")
lines.append(f"- **short**: single **{s['acc_single']:.4f}** / gated **{s['acc_gated']:.4f}**; zoomed {s['zoomed_frac']*100:.1f}% (rescue {s['zoom_rescue']} / broken {s['zoom_broken']}, net {s['zoom_net']:+d})")
lines.append(f"- **paired** (items with ≥1 variant): single Δ **{s['paired_delta_single_vs_orig']*100:+.2f}pp**, gated Δ **{s['paired_delta_gated_vs_orig']*100:+.2f}pp**; gap {s['paired_gap_orig_minus_style_gated']*100:.2f}pp; recovery_frac {s['recovery_frac']} (no mitigation; definition gives −1 when style == baseline)")
lines.append("")
lines.append("## Per-slot (variant order; each row ~equal item count)")
lines.append("")
lines.append("| slot | n | single | gated | zoomed | rescue/broken | Δ gated vs orig |")
lines.append("|---|---:|---:|---:|---:|---:|---:|")
for k, v in sorted(s['by_slot'].items()):
    lines.append(f"| short v{k} | {v['n']} | {v['acc_single']:.4f} | {v['acc_gated']:.4f} | {v['zoomed_frac']*100:.1f}% | {v['zoom_rescue']}/{v['zoom_broken']} | {(v['acc_gated']-o['acc_gated'])*100:+.2f}pp |")
lines.append("")
for key, title in [('platform','Platform'), ('ui_type','UI type'), ('group','App group')]:
    lines.append(f"## By {title} (orig vs short, gated)")
    lines.append("")
    lines.append(f"| {title} | n orig | orig single / gated | short single / gated | Δ gated |")
    lines.append("|---|---:|---|---|---:|")
    keys = sorted(set(o.get('by_'+key, {})) | set(s.get('by_'+key, {})))
    for k in keys:
        lines.append(row(k, o.get('by_'+key, {}).get(k), s.get('by_'+key, {}).get(k)))
    lines.append("")
open('style_drift/STYLE_DRIFT_SSPROFULL_SHORT.md','w').write('\n'.join(lines)+'\n')
print('\n'.join(lines))
