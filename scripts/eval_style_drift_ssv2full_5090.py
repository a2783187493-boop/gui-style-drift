#!/usr/bin/env python3
"""Instruction style-drift eval on ScreenSpot-v2 FULL 1,272 (5090 vLLM, deploy protocol; 2026-12-21 04:58 autopilot).

Question: does the deployed deploy-prompt gated accuracy hold when the user instruction is
paraphrased (Qwen4 mix_v2 / long_v3 / short_v2 variants, ~8.4 variants per instruction)?
Benchmarks: ScreenSpot-Pro 250 (official deploy baseline: single 0.536 / gated 0.584; lp_thresh=-0.35,
zoom_ratio=0.4) and ScreenSpot-v2 desktop 334 (single 0.9551 / gated 0.9611; lp_thresh=-0.35,
zoom_ratio=0.5). The original instructions are run through the exact same code path as an in-run
control (`orig`), so any mismatch with the stored baselines would be visible.

Protocol = deploy_sys_prompt (same as eval_sspro_deploy_gated.py / eval_ssv2_deploy_gated_full.py):
  system "You are Holo, a GUI grounding agent ..."; user "Locate the UI element for: {instruction}";
  T=0, max_tokens=24, stop=["}"], logprobs mean over generated tokens; zoom if lp1 <= lp_thresh;
  crop around xy1 (zoom_ratio), upscale to (W,H), re-ask, map back.
Paraphrase source: qwen4_synth/sspro_ssv2_para_{mix_v2,long_v3,short_v2}.jsonl (1,915 rows each,
i = queue row; SS-Pro rows match by annotation id, SSv2 desktop rows by order: queue i = 1581 + k).

Output: /root/outputs/style_drift_solfan.jsonl (resume-safe) + /root/outputs/style_drift_solfan.json
+ /root/STYLE_DRIFT_DONE. Verdict: per-benchmark per-style acc_single / acc_gated / zoomed_frac,
drift vs orig, per-variant spread, paired discordance.
"""
import argparse, base64, glob, io, json, os, re, threading, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

from PIL import Image

SYSTEM_PROMPT = (
    "You are Holo, a GUI grounding agent for computer-use automation. "
    "Given a screenshot and an instruction, locate the exact UI element to click. "
    "Return ONLY a JSON object {\"x\": int, \"y\": int} where x and y are integers "
    "in [0, 1000] normalized to the image with (0, 0) at the top-left corner."
)
USER_TEMPLATE = "Locate the UI element for: {instruction}"


def parse_xy(text):
    if text is None:
        return None
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        d = json.loads(t)
        if isinstance(d, dict) and "x" in d and "y" in d:
            return float(d["x"]), float(d["y"])
    except Exception:
        pass
    mx = re.search(r'"x"\s*:\s*(-?\d+(?:\.\d+)?)', t)
    my = re.search(r'"y"\s*:\s*(-?\d+(?:\.\d+)?)', t)
    if mx and my:
        return float(mx.group(1)), float(my.group(1))
    return None


def crop_box(cx, cy, w, h, ratio):
    cw = max(32, int(round(w * ratio)))
    ch = max(32, int(round(h * ratio)))
    x1 = max(0, min(w - cw, int(round(cx - cw / 2.0))))
    y1 = max(0, min(h - ch, int(round(cy - ch / 2.0))))
    return x1, y1, x1 + cw, y1 + ch


def ok_xyxy(xy, W, H, bbox):
    if xy is None:
        return False
    ax = xy[0] / 1000.0 * W
    ay = xy[1] / 1000.0 * H
    return (bbox[0] <= ax <= bbox[2]) and (bbox[1] <= ay <= bbox[3])


def ok_xywh(xy, W, H, bbox):
    if xy is None:
        return False
    ax = xy[0] / 1000.0 * W
    ay = xy[1] / 1000.0 * H
    bx, by, bw, bh = bbox
    return (bx <= ax <= bx + bw) and (by <= ay <= by + bh)


def post_json(url, payload, timeout=300):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())


def gen_point(url, model, img, instruction, max_tokens=24):
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    b64 = base64.b64encode(buf.getvalue()).decode()
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}},
                {"type": "text", "text": USER_TEMPLATE.format(instruction=instruction)},
            ]},
        ],
        "temperature": 0.0, "max_tokens": max_tokens, "stop": ["}"],
        "logprobs": True, "top_logprobs": 1,
    }
    t0 = time.time()
    r = post_json(url, payload)
    dt = time.time() - t0
    ch = r["choices"][0]
    text = ch["message"]["content"] or ""
    lps = [float(t["logprob"]) for t in ((ch.get("logprobs") or {}).get("content") or [])]
    lp = float(sum(lps) / len(lps)) if lps else -0.5
    usage = r.get("usage", {})
    return {"xy": parse_xy(text), "raw": text[:80], "lp": round(lp, 4),
            "ptok": usage.get("prompt_tokens"), "dt": round(dt, 2)}


def load_paras(para_dir, prefix="sspro_ssv2_para"):
    files = [("mix", os.path.join(para_dir, f"{prefix}_mix_v2.jsonl")),
             ("long", os.path.join(para_dir, f"{prefix}_long_v3.jsonl")),
             ("short", os.path.join(para_dir, f"{prefix}_short_v2.jsonl"))]
    by_i = {}
    for style, fn in files:
        for ln in open(fn, encoding="utf-8"):
            o = json.loads(ln)
            by_i.setdefault(o["i"], {})[style] = o.get("variants") or []
    return by_i


def build_jobs(args):
    paras = load_paras(args.para_dir, args.para_prefix)
    jobs = []
    # --- SS-Pro 250 ---
    if "sspro250" in args.datasets:
        base = json.load(open(args.sspro_base, encoding="utf-8"))["results"]
        anns = []
        for p in sorted(glob.glob(os.path.join(args.sspro_ann, "*.json"))):
            anns.extend(json.load(open(p, encoding="utf-8")))
        ann_by_id = {a["id"]: a for a in anns}
        # queue row index for each id (from queue file if present, else fall back to annotation order)
        qrows = [json.loads(l) for l in open(args.sspro_queue, encoding="utf-8")]
        qi_by_id = {r["id"]: r["i"] for r in qrows if r.get("id")}
        for k, r in enumerate(base):
            if args.limit_items and k >= args.limit_items:
                break
            a = ann_by_id[r["id"]]
            qi = qi_by_id.get(r["id"])
            vmap = paras.get(qi, {}) if qi is not None else {}
            jobs.append({"bench": "sspro250", "i": k, "id": r["id"], "style": "orig", "v": 0,
                         "instruction": a["instruction"], "img": os.path.join(args.sspro_img, a["img_filename"]),
                         "bbox": [float(x) for x in r["bbox"]], "bbox_kind": "xyxy", "item_zoom": 0.4})
            if not args.orig_only:
                for style in ("mix", "long", "short"):
                    vs = vmap.get(style, [])
                    if args.max_variants and args.max_variants > 0:
                        vs = vs[: args.max_variants]
                    for j, v in enumerate(vs):
                        if not v or not str(v).strip():
                            continue
                        jobs.append({"bench": "sspro250", "i": k, "id": r["id"], "style": style, "v": j,
                                     "instruction": v, "img": os.path.join(args.sspro_img, a["img_filename"]),
                                     "bbox": [float(x) for x in r["bbox"]], "bbox_kind": "xyxy",
                                     "item_zoom": 0.4})
    # --- SSv2 desktop 334 ---
    if "ssv2desk" in args.datasets:
        d = json.load(open(args.ssv2_data, encoding="utf-8"))
        for k, a in enumerate(d):
            if args.limit_items and k >= args.limit_items:
                break
            qi = 1581 + k  # queue order verified 334/334
            vmap = paras.get(qi, {})
            jobs.append({"bench": "ssv2desk", "i": k, "id": None, "style": "orig", "v": 0,
                         "instruction": a["instruction"],
                         "img": os.path.join(args.ssv2_img, a["img_filename"]),
                         "bbox": [float(x) for x in a["bbox"]], "bbox_kind": "xywh", "item_zoom": 0.5})
            if not args.orig_only:
                for style in ("mix", "long", "short"):
                    vs = vmap.get(style, [])
                    if args.max_variants and args.max_variants > 0:
                        vs = vs[: args.max_variants]
                    for j, v in enumerate(vs):
                        if not v or not str(v).strip():
                            continue
                        jobs.append({"bench": "ssv2desk", "i": k, "id": None, "style": style, "v": j,
                                     "instruction": v, "img": os.path.join(args.ssv2_img, a["img_filename"]),
                                     "bbox": [float(x) for x in a["bbox"]], "bbox_kind": "xywh",
                                     "item_zoom": 0.5})
    # --- SSv2 FULL 1,272 (desktop+mobile+web; same deploy protocol, zoom_ratio=0.5) ---
    if "ssv2full" in args.datasets:
        d = json.load(open(args.ssv2full_data, encoding="utf-8"))
        for k, a in enumerate(d):
            if args.limit_items and k >= args.limit_items:
                break
            qi = k  # queue order verified 1,272/1,272
            vmap = paras.get(qi, {})
            jobs.append({"bench": "ssv2full", "i": k, "id": None, "style": "orig", "v": 0,
                         "instruction": a["instruction"],
                         "img": os.path.join(args.ssv2full_img, a["img_filename"]),
                         "bbox": [float(x) for x in a["bbox"]], "bbox_kind": "xywh", "item_zoom": 0.5})
            if not args.orig_only:
                for style in ("mix", "long", "short"):
                    vs = vmap.get(style, [])
                    if args.max_variants and args.max_variants > 0:
                        vs = vs[: args.max_variants]
                    for j, v in enumerate(vs):
                        if not v or not str(v).strip():
                            continue
                        jobs.append({"bench": "ssv2full", "i": k, "id": None, "style": style, "v": j,
                                     "instruction": v, "img": os.path.join(args.ssv2full_img, a["img_filename"]),
                                     "bbox": [float(x) for x in a["bbox"]], "bbox_kind": "xywh",
                                     "item_zoom": 0.5})
    return jobs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8000/v1/chat/completions")
    ap.add_argument("--model", default="solfan")
    ap.add_argument("--datasets", default="ssv2full")
    ap.add_argument("--para_prefix", default="ssv2full_para")
    ap.add_argument("--ssv2full_data", default="/root/data/ssv2/screenspot_full_v2.json")
    ap.add_argument("--ssv2full_img", default="/root/data/ssv2/images/screenspotv2_image")
    ap.add_argument("--para_dir", default="/root/ssv2full_para")
    ap.add_argument("--sspro_base", default="/root/pace_pair/base250.json")
    ap.add_argument("--sspro_ann", default="/root/data/sspro/annotations")
    ap.add_argument("--sspro_img", default="/root/data/sspro/images")
    ap.add_argument("--sspro_queue", default="/root/pace_pair/paras/sspro_ssv2_para_queue.jsonl")
    ap.add_argument("--ssv2_data", default="/root/data/ssv2/screenspot_desktop_v2.json")
    ap.add_argument("--ssv2_img", default="/root/data/ssv2/images/screenspotv2_image")
    ap.add_argument("--lp_thresh", type=float, default=-0.35)
    ap.add_argument("--out", default="/root/outputs/style_drift_ssv2full_solfan.json")
    ap.add_argument("--jsonl", default="/root/outputs/style_drift_ssv2full_solfan.jsonl")
    ap.add_argument("--done", default="/root/STYLE_DRIFT_SSV2FULL_DONE")
    ap.add_argument("--workers", type=int, default=24)
    ap.add_argument("--limit_items", type=int, default=0)
    ap.add_argument("--max_variants", type=int, default=0)
    ap.add_argument("--orig_only", action="store_true")
    args = ap.parse_args()

    jobs = build_jobs(args)
    print(f"jobs={len(jobs)} datasets={args.datasets} (orig_only={args.orig_only})", flush=True)

    done = {}
    if os.path.exists(args.jsonl):
        for ln in open(args.jsonl, encoding="utf-8"):
            try:
                o = json.loads(ln)
                done[(o["bench"], o["i"], o["style"], o["v"])] = o
            except Exception:
                pass
    todo = [j for j in jobs if (j["bench"], j["i"], j["style"], j["v"]) not in done]
    print(f"already_done={len(done)} todo={len(todo)}", flush=True)

    lock = threading.Lock()
    jl = open(args.jsonl, "a", encoding="utf-8")
    t0 = time.time()
    nd = 0

    def run_job(j):
        img = Image.open(j["img"]).convert("RGB")
        W, H = img.size
        okf = ok_xyxy if j["bbox_kind"] == "xyxy" else ok_xywh
        err = None
        p1 = None
        for attempt in range(2):
            try:
                p1 = gen_point(args.url, args.model, img, j["instruction"])
                break
            except Exception as e:
                err = repr(e)[:160]
                time.sleep(1.0)
        if p1 is None:
            rec = {"bench": j["bench"], "i": j["i"], "id": j["id"], "style": j["style"], "v": j["v"],
                   "instruction": j["instruction"], "ok1": False, "ok": False, "zoomed": False,
                   "lp1": None, "xy1": None, "xy_final": None, "error": err}
        else:
            xy = p1["xy"]
            ok1 = okf(xy, W, H, j["bbox"])
            zoomed = False
            raw2 = None
            if xy is not None and p1["lp"] <= args.lp_thresh:
                zoomed = True
                cx, cy = xy[0] / 1000.0 * W, xy[1] / 1000.0 * H
                x1, y1, x2, y2 = crop_box(cx, cy, W, H, j["item_zoom"])
                crop = img.crop((x1, y1, x2, y2))
                cw, ch = crop.size
                up = crop.resize((W, H), Image.Resampling.LANCZOS)
                g = None
                for attempt in range(2):
                    try:
                        g = gen_point(args.url, args.model, up, j["instruction"])
                        break
                    except Exception as e:
                        err = repr(e)[:160]
                        time.sleep(1.0)
                if g is not None and g["xy"] is not None:
                    lx, ly = g["xy"][0] / 1000.0 * cw, g["xy"][1] / 1000.0 * ch
                    xy = [max(0.0, min(W - 1.0, x1 + lx)) / W * 1000.0,
                          max(0.0, min(H - 1.0, y1 + ly)) / H * 1000.0]
                    raw2 = g["raw"]
            ok = okf(xy, W, H, j["bbox"])
            rec = {"bench": j["bench"], "i": j["i"], "id": j["id"], "style": j["style"], "v": j["v"],
                   "instruction": j["instruction"], "ok1": bool(ok1), "ok": bool(ok), "zoomed": bool(zoomed),
                   "lp1": p1["lp"], "xy1": xy if p1["xy"] is None else p1["xy"], "xy_final": xy,
                   "raw1": p1["raw"], "raw2": raw2, "err": err, "dt": p1["dt"]}
        with lock:
            jl.write(json.dumps(rec, ensure_ascii=False) + "\n")
            jl.flush()
        return rec

    if todo:
        with ThreadPoolExecutor(max_workers=args.workers) as ex:
            futs = [ex.submit(run_job, j) for j in todo]
            for f in as_completed(futs):
                o = f.result()
                done[(o["bench"], o["i"], o["style"], o["v"])] = o
                nd += 1
                if nd % 250 == 0 or nd == len(todo):
                    print(f"  {nd}/{len(todo)} elapsed={time.time()-t0:.0f}s rate={nd/max(1e-9,time.time()-t0):.1f}/s", flush=True)
    jl.close()

    # ---------- aggregate ----------
    by = {}
    for k, o in done.items():
        by.setdefault((o["bench"], o["style"]), []).append(o)
    summary = {"lp_thresh": args.lp_thresh, "per_bench_style": {}}
    for bench in args.datasets.split(","):
        summary["per_bench_style"][bench] = {}
        orig_by_i = {o["i"]: o for o in by.get((bench, "orig"), [])}
        for style in ("orig", "mix", "long", "short"):
            rows = by.get((bench, style), [])
            if not rows:
                continue
            n = len(rows)
            acc_s = sum(r["ok1"] for r in rows) / n
            acc_g = sum(r["ok"] for r in rows) / n
            zf = sum(r["zoomed"] for r in rows) / n
            item = {"n": n, "acc_single": round(acc_s, 4), "acc_gated": round(acc_g, 4),
                    "zoomed_frac": round(zf, 4), "n_err": sum(1 for r in rows if r.get("err"))}
            # paired per-variant drift vs orig on first variant index if shapes match
            if style != "orig" and orig_by_i:
                # aggregate across variants: per item mean ok over variants
                per_i = {}
                for r in rows:
                    per_i.setdefault(r["i"], []).append(r)
                pairs = [(orig_by_i[i], rs) for i, rs in per_i.items() if i in orig_by_i]
                if pairs:
                    d_s = sum(sum(r["ok1"] for r in rs) / len(rs) - o["ok1"] for o, rs in pairs) / len(pairs)
                    d_g = sum(sum(r["ok"] for r in rs) / len(rs) - o["ok"] for o, rs in pairs) / len(pairs)
                    item["paired_delta_single_vs_orig"] = round(d_s, 4)
                    item["paired_delta_gated_vs_orig"] = round(d_g, 4)
            # per variant slot breakdown
            slots = {}
            for r in rows:
                slots.setdefault(r["v"], []).append(r)
            item["by_slot"] = {str(v): {"n": len(rs), "acc_single": round(sum(r["ok1"] for r in rs) / len(rs), 4),
                                        "acc_gated": round(sum(r["ok"] for r in rs) / len(rs), 4),
                                        "zoomed_frac": round(sum(r["zoomed"] for r in rs) / len(rs), 4)}
                               for v, rs in sorted(slots.items())}
            summary["per_bench_style"][bench][style] = item
    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    json.dump({"summary": summary, "n_records": len(done)}, open(args.out, "w"), ensure_ascii=False)
    print("SUMMARY " + json.dumps(summary, ensure_ascii=False), flush=True)
    print("saved " + args.out, flush=True)
    with open(args.done, "w") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S") + " n=" + str(len(done)) + "\n")


if __name__ == "__main__":
    main()