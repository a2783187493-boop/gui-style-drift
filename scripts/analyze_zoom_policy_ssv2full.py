#!/usr/bin/env python3
"""Offline per-split zoom policy analysis on SSv2-full 1,272 style-drift results (0 GPU).

Inputs: style_drift_ssv2full_solfan.jsonl + train_20261220/screenspot_full_v2.json (order = i).
Outputs: style_drift/ZOOM_POLICY_SSV2FULL.md + zoom_policy_ssv2full.json
"""
import json, random
from collections import defaultdict

ROOT = "/Users/<user>/claude-code/scratch"
rows = [json.loads(l) for l in open(f"{ROOT}/style_drift/style_drift_ssv2full_solfan.jsonl", encoding="utf-8")]
meta = json.load(open(f"{ROOT}/train_20261220/screenspot_full_v2.json", encoding="utf-8"))

# index orig rows by i
orig = {r["i"]: r for r in rows if r["style"] == "orig"}
assert len(orig) == 1272, len(orig)
assert all(meta[i]["split"] in ("desktop", "mobile", "web") for i in range(1272))

# attach split/data_type to all rows
for r in rows:
    m = meta[r["i"]]
    r["split"] = m["split"]
    r["data_type"] = m["data_type"]

STYLES = ["orig", "mix", "long", "short"]
SPLITS = ["desktop", "mobile", "web"]
THRESH = [-0.35, -0.45, -0.55, -0.65, -0.75, -0.85, -1.0, -1.2]


def acc(rs, key="ok"):
    return sum(bool(r[key]) for r in rs) / len(rs) if rs else float("nan")


def policy_acc(rs, T, mode="sweep"):
    """gated policy at lp1<=T uses pass2 outcome (r['ok']); else single (r['ok1'])."""
    if mode == "single":
        return acc(rs, "ok1")
    if mode == "gated":
        return acc(rs, "ok")
    hit = 0
    tot = 0
    for r in rs:
        tot += 1
        lp = r.get("lp1")
        use_zoom = (lp is not None and lp <= T)
        hit += int(bool(r["ok"] if use_zoom else r["ok1"]))
    return hit / tot if tot else float("nan")


def boot_delta(a, b, n=2000, seed=7):
    """paired delta acc(a)-acc(b) with 95% CI."""
    assert len(a) == len(b)
    rng = random.Random(seed)
    diffs = []
    for _ in range(n):
        idx = [rng.randrange(len(a)) for _ in range(len(a))]
        diffs.append(sum(a[i] - b[i] for i in idx) / len(a))
    diffs.sort()
    return sum(a) / len(a) - sum(b) / len(b), diffs[int(0.025 * n)], diffs[int(0.975 * n)]


out = {"thresh_sweep": {}, "per_style_split": {}, "policies": {}}
lines = ["# Per-split zoom policy on SSv2-full 1,272 (offline replay, 0 GPU, 2026-12-21)\n"]
lines.append("Inputs: `style_drift/style_drift_ssv2full_solfan.jsonl` (Solfan 0.8B deploy sys prompt, 12,112 rows) + "
             "`train_20261220/screenspot_full_v2.json` order. Zoom pass2 was run only when lp1<=-0.35, so threshold "
             "sweep is valid only for T<=-0.35 (stricter gate = subset of observed zoom rows); for lp1 in (-0.35, T] "
             "single outcome `ok1` is used. All-single / all-gated are exact.\n")

lines.append("## 1. Per split x style: single vs gated(-0.35)\n")
lines.append("| style | split | n | single | gated | zoomed | Δ gated-single | rescue | broken |")
lines.append("|---|---|---:|---:|---:|---:|---:|---:|---:|")
for st in STYLES:
    for sp in SPLITS:
        rs = [r for r in rows if r["style"] == st and r["split"] == sp]
        s = acc(rs, "ok1")
        g = acc(rs, "ok")
        z = sum(bool(r["zoomed"]) for r in rs) / len(rs)
        rescue = sum(1 for r in rs if r["zoomed"] and not r["ok1"] and r["ok"])
        broken = sum(1 for r in rs if r["zoomed"] and r["ok1"] and not r["ok"])
        out["per_style_split"].setdefault(st, {})[sp] = {
            "n": len(rs), "single": round(s, 4), "gated": round(g, 4), "zoomed": round(z, 4),
            "delta_gated_single": round(g - s, 4), "rescue": rescue, "broken": broken}
        lines.append(f"| {st} | {sp} | {len(rs)} | {s:.4f} | {g:.4f} | {z:.3f} | {g-s:+.4f} | {rescue} | {broken} |")

lines.append("\n## 2. Stricter lp_thresh sweep (per split, policy acc = zoom iff lp1<=T else single)\n")
lines.append("| split | T=-0.35 | -0.45 | -0.55 | -0.65 | -0.75 | -0.85 | -1.0 | -1.2 | single |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
for st in ["orig", "short"]:
    for sp in SPLITS:
        rs = [r for r in rows if r["style"] == st and r["split"] == sp]
        vals = [policy_acc(rs, T, "sweep") for T in THRESH]
        out["thresh_sweep"].setdefault(st, {})[sp] = {str(T): round(v, 4) for T, v in zip(THRESH, vals)}
        lines.append(f"| {st} {sp} | " + " | ".join(f"{v:.4f}" for v in vals) + f" | {acc(rs, 'ok1'):.4f} |")

lines.append("\n## 3. Deployment policy combinations (exact on observed rows)\n")
lines.append("Policies: `all_single` (zoom off); `all_gated` (current, T=-0.35 everywhere); "
             "`mobile_single` (mobile=all_single, desktop/web=all_gated); "
             "`mobile_T-0.65` (mobile gate T=-0.65, desktop/web gated -0.35); "
             "`mobile_T-0.85`; `mobile_web_single` (desktop gated only); `desktop_only` (zoom only on desktop).\n")
lines.append("| style | all_single | all_gated | mobile_single | mobile_T-0.65 | mobile_T-0.85 | mobile_web_single | desktop_only |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")

def combine(rs_by_split, kind, T_mobile=-0.65):
    tot = 0
    hit = 0.0
    for sp in SPLITS:
        rs = rs_by_split[sp]
        if kind == "all_single":
            a = policy_acc(rs, -0.35, "single")
        elif kind == "all_gated":
            a = policy_acc(rs, -0.35, "gated")
        elif kind == "mobile_single":
            a = policy_acc(rs, -0.35, "single") if sp == "mobile" else policy_acc(rs, -0.35, "gated")
        elif kind == "mobile_T":
            a = policy_acc(rs, T_mobile, "sweep") if sp == "mobile" else policy_acc(rs, -0.35, "gated")
        elif kind == "mobile_web_single":
            a = policy_acc(rs, -0.35, "single") if sp in ("mobile", "web") else policy_acc(rs, -0.35, "gated")
        elif kind == "desktop_only":
            a = policy_acc(rs, -0.35, "gated") if sp == "desktop" else policy_acc(rs, -0.35, "single")
        hit += a * len(rs)
        tot += len(rs)
    return hit / tot

for st in STYLES:
    rs_by_split = {sp: [r for r in rows if r["style"] == st and r["split"] == sp] for sp in SPLITS}
    pol = {
        "all_single": round(combine(rs_by_split, "all_single"), 4),
        "all_gated": round(combine(rs_by_split, "all_gated"), 4),
        "mobile_single": round(combine(rs_by_split, "mobile_single"), 4),
        "mobile_T-0.65": round(combine(rs_by_split, "mobile_T", -0.65), 4),
        "mobile_T-0.85": round(combine(rs_by_split, "mobile_T", -0.85), 4),
        "mobile_web_single": round(combine(rs_by_split, "mobile_web_single"), 4),
        "desktop_only": round(combine(rs_by_split, "desktop_only"), 4),
    }
    out["policies"][st] = pol
    lines.append(f"| {st} | " + " | ".join(f"{pol[k]:.4f}" for k in
                 ["all_single", "all_gated", "mobile_single", "mobile_T-0.65", "mobile_T-0.85",
                  "mobile_web_single", "desktop_only"]) + " |")

# paired bootstrap on orig: mobile_single vs all_gated (item-level over 1272)
rs_orig = {sp: [r for r in rows if r["style"] == "orig" and r["split"] == sp] for sp in SPLITS}
a, b = [], []
for sp in SPLITS:
    for r in rs_orig[sp]:
        single = r["ok1"]
        gated = r["ok"]
        a.append(int(gated if sp != "mobile" else single))
        b.append(int(gated))
d, lo, hi = boot_delta(a, b)
out["orig_mobile_single_vs_all_gated"] = {"delta": round(d, 4), "ci95": [round(lo, 4), round(hi, 4)]}
lines.append(f"\n- orig paired bootstrap mobile_single − all_gated: **{d:+.4f}** (95% CI [{lo:+.4f}, {hi:+.4f}]), n=1272.")

# data_type breakdown on orig
lines.append("\n## 4. Orig data_type breakdown (single vs gated)\n")
lines.append("| data_type | n | single | gated | Δ |")
lines.append("|---|---:|---:|---:|---:|")
for dt in ["icon", "text"]:
    rs = [r for r in rows if r["style"] == "orig" and r["data_type"] == dt]
    s, g = acc(rs, "ok1"), acc(rs, "ok")
    out.setdefault("orig_data_type", {})[dt] = {"n": len(rs), "single": round(s, 4), "gated": round(g, 4)}
    lines.append(f"| {dt} | {len(rs)} | {s:.4f} | {g:.4f} | {g-s:+.4f} |")

open(f"{ROOT}/style_drift/ZOOM_POLICY_SSV2FULL.md", "w", encoding="utf-8").write("\n".join(lines) + "\n")
json.dump(out, open(f"{ROOT}/style_drift/zoom_policy_ssv2full.json", "w"), ensure_ascii=False, indent=1)
print("\n".join(lines))