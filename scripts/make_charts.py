#!/usr/bin/env python3
"""Generate the SVG charts in ../charts/ (no external deps)."""
import os
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'charts')
os.makedirs(OUT, exist_ok=True)
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"

def esc(s): return str(s).replace('&', '&amp;').replace('<', '&lt;')

def svg(w, h, body, title):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}" font-family="{FONT}">\n'
            f'<rect width="100%" height="100%" fill="#ffffff"/>\n'
            f'<title>{esc(title)}</title>\n{body}\n</svg>\n')

def T(x, y, s, size=12, anchor='start', weight='normal', fill='#1a1a1a'):
    return f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" font-weight="{weight}" fill="{fill}">{esc(s)}</text>'

def R(x, y, w, h, fill, rx=2, extra=''):
    return f'<rect x="{x:.1f}" y="{y:.1f}" width="{max(0,w):.1f}" height="{max(0,h):.1f}" fill="{fill}" rx="{rx}" {extra}/>'

def line(x1, y1, x2, y2, stroke='#cccccc', w=1, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ''
    return f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{stroke}" stroke-width="{w}"{d}/>'

# ---------------- 1) overview: gated accuracy by benchmark x style ----------------
BENCH = [
    ('ScreenSpot-Pro full\n(n=1,581)',   [('.5933',.5933), ('.5713',.5713), ('.5707',.5707), ('.5046',.5046)]),
    ('ScreenSpot-Pro 250',               [('.6040',.6040), ('.5464',.5464), ('.5674',.5674), ('.4933',.4933)]),
    ('SSv2 desktop (n=334)',             [('.9641',.9641), ('.9133',.9133), ('.9012',.9012), ('.8714',.8714)]),
    ('SSv2 full\n(n=1,272)',             [('.9127',.9127), ('.8702',.8702), ('.8707',.8707), ('.8142',.8142)]),
    ('PointerBench pro (n=500)',         [('.6180',.6180), ('.5310',.5310), ('.5573',.5573), ('.4744',.4744)]),
]
STYLES = ['orig', 'mix', 'long', 'short']
COL = ['#4C78A8', '#F58518', '#54A24B', '#E45756']
W, H = 980, 480
L, Rr, Tp, Bt = 62, 18, 86, 78
y0, y1 = 0.45, 1.00
body = [T(24, 28, 'GUI grounding accuracy under instruction paraphrases (gated deployment)', 17, weight='700'),
        T(24, 48, 'Solfan 0.8B + deploy prompt, zoom gating lp_thresh=-0.35. Bars: original vs 3 paraphrase styles.', 12, fill='#555')]
# legend
lx = 24
for s, c in zip(STYLES, COL):
    body.append(R(lx, 62, 12, 12, c)); body.append(T(lx + 16, 72, s, 12)); lx += 70
# y grid
for gy in [0.45, 0.55, 0.65, 0.75, 0.85, 0.95, 1.0]:
    yy = Tp + (1 - (gy - y0) / (y1 - y0)) * (H - Tp - Bt)
    body.append(line(L, yy, W - Rr, yy, '#e6e6e6', 1))
    body.append(T(L - 6, yy + 4, f'{gy:.2f}', 10, anchor='end', fill='#666'))
body.append(line(L, H - Bt, W - Rr, H - Bt, '#333', 1.2))
gw = (W - L - Rr) / len(BENCH)
bw, bg = 26, 4
for gi, (name, vals) in enumerate(BENCH):
    gx = L + gi * gw + gw / 2
    tot = len(vals) * bw + (len(vals) - 1) * bg
    x = gx - tot / 2
    for vi, (lab, v) in enumerate(vals):
        yy = Tp + (1 - (v - y0) / (y1 - y0)) * (H - Tp - Bt)
        body.append(R(x, yy, bw, H - Bt - yy, COL[vi], rx=2))
        body.append(T(x + bw / 2, yy - 4, lab[1:], 9, anchor='middle', fill='#444'))
        x += bw + bg
    for li, part in enumerate(name.split('\n')):
        body.append(T(gx, H - Bt + 16 + li * 14, part, 11, anchor='middle', weight='600' if li == 0 else 'normal'))
open(os.path.join(OUT, 'overview.svg'), 'w').write(svg(W, H, '\n'.join(body), 'Style drift overview'))

# ---------------- 2) zoom policy by split ----------------
Z = [('SSv2 desktop (334)',  +0.90, +0.78), ('SSv2 web', +1.14, -0.08), ('SSv2 mobile', -1.80, -2.77)]
PBZ = [('PointerBench text', +9.8), ('PointerBench pro', +4.8), ('PointerBench sheets', -6.6)]
W, H = 980, 420
body = [T(24, 28, 'Zoom gating is split-dependent: turn zoom off on mobile (and PointerBench sheets)', 17, weight='700'),
        T(24, 48, 'Zoom effect = gated - single accuracy (pp). Positive = zoom helps, negative = zoom hurts.', 12, fill='#555')]
# panel A: SSv2 splits (orig vs short)
ax, ay, aw, ah = 60, 96, 560, 260
mid = ax + aw / 2
body.append(T(ax, 80, 'ScreenSpot-v2 full: zoom effect by split (pp)', 13, weight='600'))
body.append(line(ax, ay + ah / 2, ax + aw, ay + ah / 2, '#888', 1))
body.append(T(ax - 6, ay + ah / 2 + 4, '0', 10, anchor='end', fill='#666'))
sc = ah / 2 / 12.0  # +-12pp
for i, (nm, o, s) in enumerate(Z):
    y = ay + i * (ah / 3) + 8
    for j, (lab, val, c) in enumerate([('orig', o, '#4C78A8'), ('short', s, '#E45756')]):
        bx = mid + 4 if val >= 0 else mid - 4 - abs(val) * sc * 8
        ww = abs(val) * sc * 8 if False else abs(val) * 12
    # simple bars with fixed 22 px per pp, scaled to fit: x = mid + val*16
for i, (nm, o, s) in enumerate(Z):
    y = ay + i * (ah / 3) + 14
    body.append(T(ax, y + 12, nm, 12, weight='600'))
    for j, (lab, val, c) in enumerate([('orig', o, '#4C78A8'), ('short', s, '#E45756')]):
        yy = y + 20 + j * 22
        x1 = mid if val >= 0 else mid + val * 40
        ww = abs(val) * 40
        body.append(R(x1, yy, ww, 16, c))
        body.append(T((x1 + ww + 4) if val >= 0 else (x1 - 4), yy + 12, f'{val:+.2f} ({lab})', 10,
                      anchor='start' if val >= 0 else 'end', fill='#333'))
# panel B: PointerBench subsets (orig)
bx0, by0, bw0, bh0 = 660, 96, 300, 260
body.append(T(bx0, 80, 'PointerBench: zoom effect by subset (orig, pp)', 13, weight='600'))
body.append(line(bx0 + 180, by0, bx0 + 180, by0 + bh0, '#888', 1))
mx = bx0 + 180
for i, (nm, v) in enumerate(PBZ):
    y = by0 + i * (bh0 / 3) + 24
    x1 = mx if v >= 0 else mx + v * 22
    ww = abs(v) * 22
    c = '#4C78A8' if v >= 0 else '#E45756'
    body.append(R(x1, y, ww, 24, c))
    body.append(T(bx0, y + 16, nm, 11, weight='600'))
    body.append(T((x1 + ww + 4) if v >= 0 else x1 - 4, y + 16, f'{v:+.1f}', 11,
                  anchor='start' if v >= 0 else 'end', fill='#333'))
body.append(T(24, H - 14, 'SSv2 split numbers from style_drift_ssv2full_solfan.jsonl (orig n=1,272; short n=3,499). PointerBench from pointerbench_solfan.json (orig n=500/subset).', 10, fill='#777'))
open(os.path.join(OUT, 'zoom_policy.svg'), 'w').write(svg(W, H, '\n'.join(body), 'Zoom policy'))

# ---------------- 3) faithfulness (short paraphrases) ----------------
W, H = 980, 360
body = [T(24, 28, 'Why do terse paraphrases hurt? Faithfulness judge on ScreenSpot-Pro short variants (n=550)', 17, weight='700'),
        T(24, 48, 'VLM judge: does the shortened instruction still unambiguously identify the ground-truth bbox? (kimi-k3.1-pro judge)', 12, fill='#555')]
# panel A: faithful rate by outcome
ax, ay, aw, ah = 60, 100, 420, 200
body.append(T(ax, 88, 'Faithful rate of the short instruction', 13, weight='600'))
for i, (lab, val, n) in enumerate([('Solfan correct\n(ok1=True)', .921, 229), ('Solfan wrong\n(ok1=False)', .726, 321)]):
    x = ax + i * 210 + 40
    h = val * ah * 0.9
    body.append(R(x, ay + ah - h, 90, h, '#4C78A8' if i == 0 else '#E45756'))
    body.append(T(x + 45, ay + ah - h - 6, f'{val*100:.1f}%', 12, anchor='middle', weight='700'))
    for li, part in enumerate(lab.split('\n')):
        body.append(T(x + 45, ay + ah + 16 + li * 13, part, 11, anchor='middle'))
    body.append(T(x + 45, ay + ah + 16 + 2 * 13, f'n={n}', 10, anchor='middle', fill='#777'))
# panel B: accuracy by faithfulness
bx = 560
body.append(T(bx, 88, 'Solfan single-hit rate by judge label', 13, weight='600'))
for i, (lab, val, col) in enumerate([('faithful', .475, '#54A24B'), ('unfaithful', .170, '#E45756')]):
    x = bx + i * 210 + 30
    h = val * ah * 0.9
    body.append(R(x, ay + ah - h, 90, h, col))
    body.append(T(x + 45, ay + ah - h - 6, f'{val*100:.1f}%', 12, anchor='middle', weight='700'))
    body.append(T(x + 45, ay + ah + 16, lab, 11, anchor='middle'))
body.append(T(24, H - 14, 'Source: short_fidelity_kimi-k3.1-pro.jsonl (600 sampled SS-Pro-full short variants; 550 parsed). ~73% of short-paraphrase errors occur on instructions still judged faithful.', 10, fill='#777'))
open(os.path.join(OUT, 'faithfulness.svg'), 'w').write(svg(W, H, '\n'.join(body), 'Faithfulness'))
print('charts written:', os.listdir(OUT))
