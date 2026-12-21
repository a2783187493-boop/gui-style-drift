#!/usr/bin/env python3
"""Summarize SS-Pro full 1,581 orig vs mix_v2 + long_v3 style-drift results (run 05:40-06:1x)."""
import json, os, sys

path = sys.argv[1] if len(sys.argv) > 1 else 'style_drift/style_drift_ssprofull_mixlong_solfan.json'
d = json.load(open(path))
pb = d['summary']['per_bench_style']['ssprofull']
o = pb['orig']
styles = [s for s in ('mix', 'long') if s in pb]
lines = []
lines.append("# Style drift — SS-Pro full 1,581: orig vs mix_v2 + long_v3 (5090 vLLM Solfan 0.8B)")
lines.append("")
lines.append("2026-12-21 05:40–06:1x CST, cpod5090 vLLM Solfan 0.8B, deploy sys prompt, T=0, max_tokens=24, lp_thresh −0.35, item zoom 0.4, 24 workers.")
lines.append(f"- records: **{d['n_records']}**; **n_err=0**")
lines.append(f"- **orig**: single **{o['acc_single']:.4f}** / gated **{o['acc_gated']:.4f}**; zoomed {o['zoomed_frac']*100:.1f}% (rescue {o['zoom_rescue']} / broken {o['zoom_broken']}, net {o['zoom_net']:+d})")
for st in styles:
    s = pb[st]
    lines.append(f"- **{st}**: single **{s['acc_single']:.4f}** / gated **{s['acc_gated']:.4f}**; zoomed {s['zoomed_frac']*100:.1f}% (rescue {s['zoom_rescue']} / broken {s['zoom_broken']}, net {s['zoom_net']:+d}); paired gated Δ **{s['paired_delta_gated_vs_orig']*100:+.2f}pp**, single Δ {s['paired_delta_single_vs_orig']*100:+.2f}pp")
lines.append("")
lines.append("## Cross-style table (SS-Pro full 1,581, gated / single)")
lines.append("")
lines.append("| style | n | single | gated | Δ single vs orig | Δ gated vs orig | zoomed | rescue/broken |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
lines.append(f"| orig | {o['n']} | {o['acc_single']:.4f} | {o['acc_gated']:.4f} | — | — | {o['zoomed_frac']*100:.1f}% | {o['zoom_rescue']}/{o['zoom_broken']} |")
for st in styles:
    s = pb[st]
    lines.append(f"| {st} | {s['n']} | {s['acc_single']:.4f} | {s['acc_gated']:.4f} | {(s['acc_single']-o['acc_single'])*100:+.2f}pp | {(s['acc_gated']-o['acc_gated'])*100:+.2f}pp | {s['zoomed_frac']*100:.1f}% | {s['zoom_rescue']}/{s['zoom_broken']} |")
# include short from prior run if available
sp = 'style_drift/style_drift_ssprofull_solfan.json'
if os.path.exists(sp):
    pbs = json.load(open(sp))['summary']['per_bench_style']['ssprofull']
    if 'short' in pbs:
        s = pbs['short']; oo = pbs['orig']
        lines.append(f"| short* | {s['n']} | {s['acc_single']:.4f} | {s['acc_gated']:.4f} | {(s['acc_single']-oo['acc_single'])*100:+.2f}pp | {(s['acc_gated']-oo['acc_gated'])*100:+.2f}pp | {s['zoomed_frac']*100:.1f}% | {s['zoom_rescue']}/{s['zoom_broken']} |")
        lines.append("")
        lines.append("*short from prior run (05:24–05:42, orig 1,581 = .5376/.5933).*")
lines.append("")
for st in styles:
    s = pb[st]
    lines.append(f"## {st}: per-slot")
    lines.append("")
    lines.append("| slot | n | single | gated | zoomed | rescue/broken | Δ gated vs orig |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|")
    for k, v in sorted(s['by_slot'].items(), key=lambda kv: int(kv[0])):
        lines.append(f"| {st} v{k} | {v['n']} | {v['acc_single']:.4f} | {v['acc_gated']:.4f} | {v['zoomed_frac']*100:.1f}% | {v['zoom_rescue']}/{v['zoom_broken']} | {(v['acc_gated']-o['acc_gated'])*100:+.2f}pp |")
    lines.append("")
    for key, title in [('platform', 'Platform'), ('ui_type', 'UI type'), ('group', 'App group')]:
        lines.append(f"### {st} by {title} (orig vs {st}, gated)")
        lines.append("")
        lines.append(f"| {title} | n orig | orig single / gated | {st} single / gated | Δ gated |")
        lines.append("|---|---:|---|---|---:|")
        keys = sorted(set(o.get('by_'+key, {})) | set(s.get('by_'+key, {})))
        for k in keys:
            a = o.get('by_'+key, {}).get(k); b = s.get('by_'+key, {}).get(k)
            if a is None or b is None:
                lines.append(f"| {k} | — | — | — | — |")
            else:
                lines.append(f"| {k} | {a['n']} | {a['acc_single']:.4f} / {a['acc_gated']:.4f} | {b['acc_single']:.4f} / {b['acc_gated']:.4f} | {(b['acc_gated']-a['acc_gated'])*100:+.2f}pp |")
        lines.append("")
outp = 'style_drift/STYLE_DRIFT_SSPROFULL_MIXLONG.md'
open(outp, 'w').write('\n'.join(lines)+'\n')
print('\n'.join(lines[:80]))
print('saved', outp)
